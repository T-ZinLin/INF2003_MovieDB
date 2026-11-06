"""Opt-in verification. Accept local server executables only, never database URLs."""

from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
from unittest.mock import patch

from bson import Decimal128, Int64, json_util
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, WriteError

from verify_demo_mysql import ROOT, SCHEMA, PROPOSAL, sandbox, install, connect_test_user, denied, sql
from app.demo_movies import DemoMovies
from app.demo_sync import DemoSync
from app.movies import TITLE_PREFIX_QUERY


@contextmanager
def mongo_sandbox(binary, directory, port):
    flags = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    proc = subprocess.Popen([str(binary), "--dbpath", str(directory), "--port", str(port),
                             "--bind_ip", "127.0.0.1", "--logpath", str(directory / "sandbox.log"),
                             "--logappend", "--setParameter", "diagnosticDataCollectionEnabled=false"],
                            stdout=subprocess.DEVNULL, **flags)
    client = MongoClient("127.0.0.1", port, directConnection=True, serverSelectionTimeoutMS=12000)
    try:
        parsed = client.admin.command("getCmdLineOpts")["parsed"]
        assert Path(parsed["storage"]["dbPath"]).resolve() == directory
        assert parsed["net"]["bindIp"] == "127.0.0.1" and parsed["net"]["port"] == port
        status = client.admin.command("serverStatus")
        assert proc.pid == status["pid"] and proc.poll() is None
        print("Disposable MongoDB:", status["version"], port, directory, flush=True)
        try:
            yield client[SCHEMA]
        finally:
            try:
                client.admin.command("shutdown", force=True, timeoutSecs=0)
            except ConnectionFailure:
                pass
    finally:
        client.close()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=10)


def install_sql(admin, options):
    with admin.cursor() as cur:
        install(cur, (ROOT / "sql/schema.sql").read_text())
        cur.execute("INSERT INTO Movie (movie_id,title) VALUES(7,'Imported')")
        cur.execute("CREATE USER 'movie_demo_definer'@'localhost' ACCOUNT LOCK")
        writer = connect_test_user(cur, options, "movie_demo_writer")
        worker = connect_test_user(cur, options, "movie_demo_sync")
        for path in (PROPOSAL, ROOT / "sql/proposals/stage4d2_demo_sync.sql"):
            proposal = path.read_text()
            install(cur, proposal)
            for grant in re.findall(r"^-- (GRANT .*?;)$", proposal, re.M | re.S):
                cur.execute(grant.replace("\n-- ", "\n").replace("DB_NAME.", SCHEMA + "."))
    with worker() as cn:
        denied(cn, "UPDATE Demo_Movie_State SET synced_revision=revision")
        denied(cn, "UPDATE Movie SET title='bad' WHERE movie_id=7")
        denied(cn, "CALL demo_movie_write('delete',7,1,'',NULL,NULL,NULL,NULL)")
    with writer() as cn:
        denied(cn, "CALL demo_sync_ack(7,1)")
    return DemoMovies(writer), worker


def inspect_visibility_plans(admin):
    # Estimates only, on the disposable schema. Cardinality here is deliberately tiny.
    title_sql = TITLE_PREFIX_QUERY.replace("WHERE m.title", "WHERE m.app_owned = FALSE AND m.title")
    for label, query, params in (
        ("Filtered title", title_sql, ("Imp%", 20)),
        ("Country association counts", "SELECT country_id,COUNT(*) FROM Movie_Country GROUP BY country_id", ()),
        ("Imported country association counts", """
            SELECT j.country_id,COUNT(*) FROM Movie_Country j JOIN Movie m ON m.movie_id=j.movie_id
            WHERE m.app_owned=FALSE GROUP BY j.country_id""", ()),
    ):
        plan = sql(admin, "EXPLAIN FORMAT=TREE " + query, params)[0][0]
        print(label, [line.strip().split(" (")[0].split(" over ")[0]
                      for line in plan.splitlines() if any(op in line.lower() for op in ("scan", "lookup", "join"))])


def verify(mysql_binary, mongo_binary):
    with sandbox(mysql_binary) as (admin, options):
        repo, worker = install_sql(admin, options)
        def state(i):
            return sql(admin, "SELECT revision,synced_revision,is_deleted FROM Demo_Movie_State WHERE movie_id=%s", (i,))[0]
        with tempfile.TemporaryDirectory(prefix="inf2003-4d2-mongo-") as temp:
            directory = Path(temp).resolve()
            assert directory.parent == Path(tempfile.gettempdir()).resolve() and directory.name.startswith("inf2003-4d2-mongo-")
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            with mongo_sandbox(mongo_binary, directory, port) as db:
                db.create_collection("demo_profiles", validator=json_util.loads(
                    (ROOT / "mongodb/validators/demo_profiles.json").read_text()),
                    validationLevel="strict", validationAction="error")
                db.movies.insert_one({"_id":Int64(7), "title":"Imported"})
                sync = DemoSync(worker, db)
                i = repo.create({"title":"First", "budget":2**63-1, "release_date":date(2000,2,29),
                                 "vote_average":Decimal("0.125")})
                assert sync.reconcile() == [{"movie_id":i, "revision":1, "status":"applied"}]
                doc = db.demo_profiles.find_one({"_id":i})
                assert type(doc["_id"]) is Int64 and type(doc["revision"]) is Int64
                assert doc["release_date"] == datetime(2000,2,29)
                assert type(doc["financials"]["budget"]) is Int64 and doc["financials"]["budget"] == 2**63-1
                assert doc["ratings"]["vote_average"] == Decimal128("0.125")
                assert sync.sync_one(i)["status"] == "already applied" and state(i) == (1,1,0)
                db.demo_profiles.update_one({"_id":i}, {"$set":{"notes":"keep", "ratings.note":"keep nested"}})
                # Capture an earlier committed SQL snapshot as a delayed worker would.
                old = sync._rows("WHERE movie_id = %s", (i,))[0]
            repo.update(i,1,{"title":"Changed","budget":None,"release_date":None,"vote_average":0})
            with MongoClient("127.0.0.1", port, directConnection=True, serverSelectionTimeoutMS=300) as offline:
                failed = DemoSync(worker, offline[SCHEMA]).reconcile()
                assert "Mongo failure" in failed[0]["status"] and state(i) == (2,1,0)
            with mongo_sandbox(mongo_binary, directory, port) as db:
                sync = DemoSync(worker, db)
                assert sync.reconcile()[0]["status"] == "applied" and state(i) == (2,2,0)
                assert "ahead" in sync._process(old)["status"]
                doc = db.demo_profiles.find_one({"_id":i})
                assert doc["notes"] == "keep" and doc["ratings"]["note"] == "keep nested"
                assert doc["release_date"] is None and doc["financials"]["budget"] is None
                assert doc["ratings"]["vote_average"] == Decimal128("0.000")

                repo.update(i,2,{"title":"Third"})
                sql(admin,f"REVOKE EXECUTE ON PROCEDURE {SCHEMA}.demo_sync_ack FROM 'movie_demo_sync'@'localhost'")
                assert "unconfirmed" in sync.sync_one(i)["status"] and state(i) == (3,2,0)
                assert db.demo_profiles.find_one({"_id":i})["revision"] == 3
                sql(admin,f"GRANT EXECUTE ON PROCEDURE {SCHEMA}.demo_sync_ack TO 'movie_demo_sync'@'localhost'")
                assert sync.sync_one(i)["status"] == "already applied" and state(i) == (3,3,0)

                repo.update(i,3,{"title":"Fourth"})
                acknowledge = sync._ack
                def retire_before_ack(row):
                    repo.delete(i,4)
                    acknowledge(row)
                with patch.object(sync,"_ack",side_effect=retire_before_ack):
                    assert "changed" in sync.sync_one(i)["status"]
                assert state(i) == (5,3,1)
                assert sync.reconcile()[0]["status"] == "applied" and state(i) == (5,5,1)
                assert "ahead" in sync._process(old)["status"]
                assert sync.sync_one(i)["status"] == "already applied"
                doc = db.demo_profiles.find_one({"_id":i})
                assert doc["is_deleted"] is True and "title" not in doc and "release_date" not in doc
                assert doc["ratings"] == {"note":"keep nested"} and "budget" not in doc["financials"]
                assert doc["notes"] == "keep" and db.demo_profiles.count_documents({"_id":i}) == 1

                # DELETE can overtake a CREATE that Mongo never received.
                unseen = repo.create({"title":"Unprojected"})
                repo.delete(unseen,1)
                assert sync.sync_one(unseen)["status"] == "applied"
                assert db.demo_profiles.find_one({"_id":unseen})["is_deleted"] is True
                assert sync.sync_one(7)["status"] == "no demo registry entry"
                collision = repo.create({"title":"Blocked"})
                sentinel = {"_id":Int64(collision),"title":"Imported sentinel"}
                db.movies.insert_one(sentinel.copy())
                assert "imported" in sync.sync_one(collision)["status"]
                assert db.movies.find_one({"_id":collision}) == sentinel and state(collision) == (1,0,0)
                assert db.demo_profiles.find_one({"_id":collision}) is None
                # Same-revision divergences and corrupt SQL ownership stay visible.
                other = repo.create({"title":"Correct"})
                assert sync.sync_one(other)["status"] == "applied"
                db.demo_profiles.update_one({"_id":other},{"$set":{"title":"Diverged"}})
                assert "different shared content" in sync.sync_one(other)["status"]
                sql(admin,"UPDATE Movie SET app_owned=0 WHERE movie_id=%s",(other,))
                assert "invalid MySQL ownership" in sync.sync_one(other)["status"]
                third = repo.create({"title":"Another pending ID"})
                pending = sorted([third,collision])
                first = sync.reconcile(limit=1)
                second = sync.reconcile(after_id=first[0]["movie_id"],limit=1)
                assert [first[0]["movie_id"],second[0]["movie_id"]] == pending
                try:
                    db.demo_profiles.insert_one({"_id":Int64(other+1),"title":"Missing ownership"})
                except WriteError as exc:
                    assert exc.code == 121
                else:
                    raise AssertionError("Expected strict validator rejection")
            inspect_visibility_plans(admin)
            print("PASS native CRUD projection, stale work, retries, outages, ownership, metadata, exact types and ACK races")


if __name__ == "__main__":
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit("Run unoptimized Python with paths to mysqld and mongod.")
    verify(*(Path(path).resolve(strict=True) for path in sys.argv[1:]))
