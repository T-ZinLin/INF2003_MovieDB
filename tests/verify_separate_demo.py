"""Stage 4D-4 verification or interactive rehearsal using disposable servers only."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
from unittest.mock import patch

from bson import Decimal128, Int64, json_util
import mysql.connector
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, OperationFailure

from verify_demo_mysql import ROOT, sandbox, install, sql, denied, CALL
from verify_demo_sync import mongo_sandbox
from verify_demo_ui import HiddenInputs, check
from test_app_profiles import movie_fixture
from app import create_app
from app.demo_movies import ID_BASE
from app.demo_setup import activate_demo

CAT = "movie_industry_db"
DEMO = "movie_demo"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def install_option_b(admin, options):
    config = {"MYSQL_HOST": "127.0.0.1", "MYSQL_PORT": options["port"], "MYSQL_DATABASE": CAT,
              "MYSQL_USER": "movie_app", "MONGODB_DATABASE": CAT}
    with admin.cursor() as cur:
        cur.execute("CREATE DATABASE movie_industry_db")
        cur.execute("USE movie_industry_db")
        install(cur, (ROOT / "sql/schema.sql").read_text(), schema=CAT)
        install(cur, (ROOT / "sql/views/analytics_views.sql").read_text(), schema=CAT)
        cur.execute("INSERT INTO Movie(movie_id,title,release_date,budget) VALUES(7,'Imported','2020-01-01',99),(%s,'SQL only',NULL,NULL)", (ID_BASE,))
        for label, junction, key in (("Genre","Movie_Genre","genre_id"), ("Production_Company","Movie_Company","company_id"),
                                      ("Country","Movie_Country","country_id"), ("Language","Movie_Language","language_id")):
            cur.execute(f"INSERT INTO {label}({key},name) VALUES(1,'Fixture')")
            cur.execute(f"INSERT INTO {junction}(movie_id,{key}) VALUES(7,1)")
        cur.execute("CREATE DATABASE movie_demo")
        cur.execute("USE movie_demo")
        cur.execute("CREATE USER 'movie_demo_definer'@'localhost' ACCOUNT LOCK")
        for user, key in (("movie_app","MYSQL_PASSWORD"), ("movie_demo_writer","DEMO_MYSQL_WRITER_PASSWORD"),
                          ("movie_demo_sync","DEMO_MYSQL_SYNC_PASSWORD")):
            config[key] = secrets.token_hex(32)
            cur.execute(f"CREATE USER '{user}'@'localhost' IDENTIFIED BY %s", (config[key],))
        cur.execute("GRANT SELECT ON movie_industry_db.* TO 'movie_app'@'localhost'")
        install(cur, (ROOT / "sql/proposals/stage4d4_separate_demo.sql").read_text(), schema=DEMO)
    for user, key in (("movie_demo_writer","DEMO_MYSQL_WRITER_PASSWORD"), ("movie_demo_sync","DEMO_MYSQL_SYNC_PASSWORD")):
        with mysql.connector.connect(**dict(options, database=DEMO), user=user, password=config[key]) as cn:
            denied(cn, "DELETE FROM movie_industry_db.Movie WHERE movie_id=7")
            denied(cn, "DELETE FROM Movie WHERE movie_id=7")
            denied(cn, "UPDATE Demo_Movie_State SET synced_revision=revision")
            if user.endswith("writer"):
                denied(cn, "CALL demo_sync_ack(7,1)")
                denied(cn, CALL, ("create", ID_BASE, None, "title", "SQL collision",None,None,None), (1062,))
            else:
                denied(cn, CALL, ("delete", ID_BASE, 1, "",None,None,None,None))
    return config


@contextmanager
def authenticated_server(binary, directory, port, password):
    """Reopen only a directory bootstrapped by our verified temporary fixture."""
    proc = subprocess.Popen([str(binary), "--auth", "--bind_ip", "127.0.0.1", "--port", str(port),
                             "--dbpath", str(directory), "--logpath", str(directory / "auth.log"), "--logappend"],
                            stdout=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        with MongoClient("127.0.0.1", port, username="fixture_admin", password=password, authSource="admin",
                         directConnection=True, serverSelectionTimeoutMS=15000) as client:
            parsed = client.admin.command("getCmdLineOpts")["parsed"]
            status = client.admin.command("serverStatus")
            assert status["pid"] == proc.pid and proc.poll() is None
            assert Path(parsed["storage"]["dbPath"]).resolve() == directory and parsed["security"]["authorization"] == "enabled"
            print("Authenticated disposable MongoDB", status["version"], port, flush=True)
            try:
                yield client.movie_demo
            finally:
                try:
                    client.admin.command("shutdown", force=True, timeoutSecs=0)
                except ConnectionFailure:
                    pass
    finally:
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(10)


def catalogue_results(http):
    outputs = []
    for path in ("/analytics", "/analytics/company", "/analytics/financial", "/analytics/country", "/analytics/language"):
        res = http.post(path, data={"genre": "Fixture", "year_start":"2020", "year_end_exclusive":"2021"})
        assert res.status_code == 200, path
        outputs.append(res.data)
    return outputs


def expect_activation_refused(config):
    app = create_app(config)
    try:
        activate_demo(app)
    except ValueError:
        assert not app.config["DEMO_WRITES_ENABLED"] and "demo_services" not in app.extensions
    else:
        raise AssertionError("Unsafe activation succeeded")
    finally:
        app.extensions["mongodb"].close()


def verify(app, admin, server, serve):
    http = app.test_client()
    base = "/demo-movies"
    check(http.get(base), 200, "Awaiting database deployment approval")
    with server() as db:
        activate_demo(app)
        repo, sync = app.extensions["demo_services"]
        try:
            if serve:
                print("Open http://127.0.0.1:5003/demo-movies (Ctrl+C cleans up the rehearsal)", flush=True)
                app.run(host="127.0.0.1", port=5003, debug=False, use_reloader=False, load_dotenv=False)
                return
            for op in (lambda: sync.profiles.delete_one({"_id": ID_BASE}),
                       lambda: sync.profiles.database.movies.insert_one({"_id": 7}),
                       lambda: sync.profiles.database.client[CAT].movies.update_one({"_id":7},{"$set":{"title":"bad"}})):
                try:
                    op()
                except OperationFailure as exc:
                    assert exc.code == 13
                else:
                    raise AssertionError("Expected MongoDB role denial")
            check(http.get("/movies?q=Imported"), 200, "Imported")
            check(http.get("/movies/7"), 200, "Imported profile")
            baseline = catalogue_results(http)
            for collision in (ID_BASE, ID_BASE + 1):  # present only in catalogue SQL or only in catalogue Mongo
                with patch.object(repo, "allocate_id", return_value=collision):
                    fields = HiddenInputs(http.get(base + "/new")).fields
                assert http.post(base + "/new", data=dict(fields, title="Occupied")).status_code == 409
                assert sync.state(collision) is None
            fields = HiddenInputs(http.get(base + "/new")).fields
            create = dict(fields, title="Demonstration", release_date="2020-02-29", budget="12345", vote_average="7.125")
            res = http.post(base + "/new", data=create)
            assert res.status_code == 303
            path = res.location
            i = int(path.rsplit("/",1)[1])
            check(http.get(path), 200, "Verified profile revision 1")
            assert repo.read(i)["title"] == "Demonstration" and sync.state(i)["synced_revision"] == 1
            assert db.demo_profiles.find_one({"_id":i})["ratings"]["vote_average"] == Decimal128("7.125")
            assert http.post(base + "/new", data=create).status_code == 409
            check(http.get("/movies?q=Demonstration"), 200, "No movies match")
            assert http.get(f"/movies/{i}").status_code == 404
            assert catalogue_results(http) == baseline
            edit = dict(HiddenInputs(http.get(path + "/edit")).fields, title="Second")
            assert http.post(path + "/edit", data=edit).status_code == 303
            check(http.get(path), 200, "Verified profile revision 2")
            assert http.post(path + "/edit", data=edit).status_code == 409
            for action in ("edit","delete"):
                assert http.post(f"{base}/7/{action}", data=dict(edit, confirm="delete")).status_code == 404
            edit = dict(HiddenInputs(http.get(path + "/edit")).fields, title="During outage")
        finally:
            if serve:
                sync.profiles.database.client.close()
    # A real process outage; the independent imported-profile read still works.
    assert http.post(path + "/edit", data=edit).status_code == 303
    check(http.get(path), 200, "Pending synchronisation")
    assert sync.state(i)["revision"] == 3 and sync.state(i)["synced_revision"] == 2
    check(http.get("/movies/7"), 200, "Imported profile")
    with server() as db:
        assert http.post(path + "/reconcile", data={"csrf":fields["csrf"]}).status_code == 303
        check(http.get(path), 200, "Verified profile revision 3")
        old = sync.state(i)
        deletion = dict(HiddenInputs(http.get(path + "/delete")).fields, confirm="delete")
        assert http.post(path + "/delete", data=deletion).status_code == 303
        state = sync.state(i)
        assert state["is_deleted"] and state["revision"] == state["synced_revision"] == 4
        assert "ahead" in sync._process(old)["status"]
        tomb = db.demo_profiles.find_one({"_id": i})
        assert tomb["revision"] == 4 and tomb["is_deleted"] and "title" not in tomb
        assert sql(admin, "SELECT title FROM movie_industry_db.Movie WHERE movie_id=7") == [("Imported",)]
        assert repo.read(i) is None
    sync.profiles.database.client.close()
    print("PASS Option B CRUD, collisions in both catalogues, restricted roles, all five dashboards, physical outage/retry and tombstone.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--mysqld", type=Path, default=Path("C:/Program Files/MySQL/MySQL Server 8.4/bin/mysqld.exe"))
    parser.add_argument("--mongod", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Sandbox identity checks require unoptimised Python.")
    programs = Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs/INF2003-MongoDB"
    binary = args.mongod or next(iter(sorted(programs.glob("*/bin/mongod.exe"), reverse=True)), None)
    if not binary or not binary.is_file() or not args.mysqld.is_file():
        parser.error("Supply local server binaries via --mysqld and --mongod.")
    with sandbox(args.mysqld.resolve()) as (admin, options), tempfile.TemporaryDirectory(prefix="inf2003-4d4-") as temp:
        root = Path(temp).resolve()
        assert root.parent == Path(tempfile.gettempdir()).resolve() and root.name.startswith("inf2003-4d4-")
        source, target = root/"catalogue", root/"demo"
        source.mkdir()
        target.mkdir()
        config = install_option_b(admin, options)
        port = free_port()
        with mongo_sandbox(binary, source, port) as fixture:
            imported = fixture.client[CAT].movies
            imported.insert_one(dict(movie_fixture(), _id=Int64(7), title="Imported profile"))
            imported.insert_one({"_id":Int64(ID_BASE+1), "title":"Mongo only"})
            config["MONGODB_URI"] = f"mongodb://127.0.0.1:{port}/?directConnection=true"
            demo_port = free_port()
            password = secrets.token_hex(32)
            config.update(DEMO_MONGO_PORT=demo_port, DEMO_MONGO_SYNC_PASSWORD=secrets.token_hex(32))
            # Private empty fixture only: verify PID and dbpath before provisioning.
            with mongo_sandbox(binary, target, demo_port) as fresh:
                db = fresh.client[DEMO]
                fresh.client.admin.command("createUser","fixture_admin",pwd=password,roles=["root"])
                validators = ROOT / "mongodb/validators"
                db.create_collection("demo_profiles", validator=json_util.loads((validators/"demo_profiles.json").read_text()),
                                     validationLevel="strict", validationAction="error")
                db.command(json.loads((validators/"demo_sync_role.json").read_text()))
                db.command("createUser","movie_demo_sync",pwd=config["DEMO_MONGO_SYNC_PASSWORD"],roles=["demoProjector"])
                if not args.serve:
                    expect_activation_refused(dict(config, DEMO_MONGO_PORT=port))
                    expect_activation_refused(config)  # dedicated process, credentials exist, authorization still off
            app = create_app(dict(config, TESTING=not args.serve))
            try:
                verify(app, admin, lambda: authenticated_server(binary, target, demo_port, password), args.serve)
            finally:
                app.extensions["mongodb"].close()


if __name__ == "__main__":
    main()
