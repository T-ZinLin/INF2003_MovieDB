"""Opt-in native verification. Run with the project Python and an 8.4 mysqld path.

Always boot a new local instance. Never accept a connection URL or read .env.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
import configparser
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

import mysql.connector as mysql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.demo_movies import CommitUnconfirmed, DemoConflict, DemoMovies, ID_BASE, NotOwned
from app.filters import GENRE_DATE_QUERY
from app.movies import TITLE_PREFIX_QUERY
from app.rankings import HIGHEST_REVENUE, TOP_RATED

SCHEMA = "demo_crud_verify"
PROPOSAL = ROOT / "sql/proposals/stage4d1_demo_movies.sql"


@contextmanager
def sandbox(binary):
    version = subprocess.check_output([binary, "--no-defaults", "--version"], text=True)
    if not re.search(r"Ver 8\.4\.", version):
        raise ValueError("Expected a MySQL 8.4 server binary.")
    parent = Path(tempfile.gettempdir()).resolve()
    folder = Path(tempfile.mkdtemp(prefix="inf2003-4d1-", dir=parent)).resolve()
    nonce = secrets.token_hex(16)
    marker = folder / "sandbox-owner"
    marker.write_text(nonce)
    proc = None
    try:
        data = folder / "data"
        args = [str(binary), "--no-defaults", f"--basedir={binary.parent.parent}",
                f"--datadir={data}", f"--log-error={folder / 'server.log'}",
                "--innodb-buffer-pool-size=32M", "--skip-log-bin"]
        flags = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
        subprocess.run([*args, "--initialize-insecure"], check=True, timeout=90, **flags)
        config = configparser.ConfigParser()
        config.read(data / "auto.cnf")
        uuid = config["auto"]["server-uuid"]
        password = secrets.token_hex(32)
        init = folder / "boot.sql"
        init.write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{password}';\n")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        pidfile = folder / "server.pid"
        proc = subprocess.Popen([*args, "--no-monitor", "--bind-address=127.0.0.1", f"--port={port}", "--mysqlx=OFF",
                                 f"--pid-file={pidfile}", f"--init-file={init}"], **flags)
        options = dict(host="127.0.0.1", port=port, connection_timeout=2, read_timeout=8,
                       write_timeout=8, allow_local_infile=False, use_pure=True)
        end = time.monotonic() + 35
        while proc.poll() is None and time.monotonic() < end:
            try:
                admin = mysql.connect(**options, user="root", password=password, autocommit=True)
                break
            except mysql.Error:
                time.sleep(.15)
        else:
            raise RuntimeError("Disposable server failed to start.")
        with admin, admin.cursor() as cur:
            cur.execute("SELECT @@server_uuid, @@datadir, @@port, VERSION(), @@bind_address")
            actual_uuid, location, actual_port, version, address = cur.fetchone()
            if (actual_uuid != uuid or Path(location).resolve() != data or actual_port != port
                    or int(pidfile.read_text()) != proc.pid or address != "127.0.0.1"):
                raise RuntimeError("Sandbox identity mismatch.")
            init.unlink()
            cur.execute("SHOW DATABASES")
            assert {row[0] for row in cur} <= {"performance_schema", "sys", "mysql", "information_schema"}
            print("Isolated instance:", version, uuid, address, port, data, flush=True)
            cur.execute(f"CREATE DATABASE {SCHEMA}")
            cur.execute(f"USE {SCHEMA}")
            try:
                yield admin, dict(options, database=SCHEMA)
            finally:
                cur.execute("SHUTDOWN")
                proc.wait(timeout=20)
    finally:
        if proc is not None and proc.poll() is None:
            # Only this Popen handle belongs to us. No service or PID lookup.
            proc.terminate()
            proc.wait(timeout=15)
        if folder.resolve().parent != parent or marker.read_text() != nonce or not folder.name.startswith("inf2003-4d1-"):
            raise RuntimeError("Refusing sandbox cleanup after identity mismatch.")
        shutil.rmtree(folder)
        print("Removed isolated instance and temporary files.", flush=True)


def install(cur, source, *, schema=SCHEMA):
    """Execute CLI-style DDL in our selected schema; never follow source USE commands."""
    cur.execute("SELECT DATABASE()")
    assert cur.fetchone() == (schema,)
    delimiter, pending = ";", []
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        if stripped.upper().startswith("USE "):
            if stripped in (f"USE {schema};", f"USE `{schema}`;"):
                continue
            raise ValueError("Schema-selection directives are forbidden in the installer.")
        if stripped.startswith("DELIMITER "):
            assert not pending
            delimiter = stripped.split()[1]
            continue
        pending.append(line)
        if stripped.endswith(delimiter):
            cur.execute("\n".join(pending).rstrip()[:-len(delimiter)])
            pending.clear()
    assert not pending


def connect_test_user(cur, options, user):
    password = secrets.token_hex(32)
    cur.execute(f"CREATE USER '{user}'@'localhost' IDENTIFIED BY %s", (password,))
    return lambda: mysql.connect(**options, user=user, password=password, autocommit=False)


def sql(connection, statement, params=()):
    with connection.cursor() as cur:
        cur.execute(statement, params)
        return cur.fetchall() if cur.with_rows else cur.rowcount


def denied(connection, statement, params=(), codes=(1142, 1143, 1370)):
    try:
        sql(connection, statement, params)
    except mysql.Error as exc:
        if exc.errno not in codes:
            raise
        connection.rollback()
        return exc.errno
    raise AssertionError("Unexpectedly permitted: " + statement)


CALL = "CALL demo_movie_write(%s,%s,%s,%s,%s,%s,%s,%s)"


def check(admin, options):
    with admin.cursor() as cur:
        install(cur, (ROOT / "sql/schema.sql").read_text())
        cur.execute("INSERT INTO Movie (movie_id,title) VALUES (%s,'Imported'),(7,'Other import')", (ID_BASE,))
        cur.execute("CREATE USER 'movie_demo_definer'@'localhost' ACCOUNT LOCK")
        writer = connect_test_user(cur, options, "movie_demo_writer")
        reader = connect_test_user(cur, options, "fixture_reader")
        proposal = PROPOSAL.read_text()
        install(cur, proposal)
        grants = re.findall(r"^-- (GRANT .*?;)$", proposal, re.M | re.S)
        assert len(grants) == 5
        for grant in grants:
            cur.execute(grant.replace("\n-- ", "\n").replace("DB_NAME.", SCHEMA + "."))
        cur.execute(f"GRANT SELECT ON {SCHEMA}.* TO 'fixture_reader'@'localhost'")
    repo = DemoMovies(writer)

    def state(i):
        return sql(admin, """SELECT m.title,s.revision,s.synced_revision,s.is_deleted
            FROM Demo_Movie_State s LEFT JOIN Movie m USING(movie_id) WHERE s.movie_id=%s""", (i,))

    def expect(kind, fn):
        try:
            fn()
        except kind as exc:
            return exc
        raise AssertionError("Expected " + kind.__name__)

    with writer() as w, reader() as r:
        for conn in (w, r):
            grants = [row[0] for row in sql(conn, "SHOW GRANTS")]
            print(*grants, sep="\n")
        for op in ("UPDATE Movie SET title='X' WHERE movie_id=%s", "DELETE FROM Movie WHERE movie_id=%s",
                   "UPDATE Movie SET app_owned=1 WHERE movie_id=%s", "DELETE FROM Demo_Movie WHERE movie_id=%s",
                   "UPDATE Demo_Movie SET title='X' WHERE movie_id=%s",
                   "INSERT INTO Demo_Movie_State(movie_id) VALUES(%s)",
                   "UPDATE Demo_Movie_State SET is_deleted=0 WHERE movie_id=%s"):
            denied(w, op, (ID_BASE,))
        denied(w, "REPLACE INTO Movie(movie_id,title) VALUES(%s,'X')", (ID_BASE,))
        denied(w, "INSERT INTO Movie(movie_id,title) VALUES(%s,'X') ON DUPLICATE KEY UPDATE title='X'", (ID_BASE,))
        denied(r, CALL, ("create", ID_BASE+1, None, "title", "X", None, None, None))
        denied(r, "UPDATE Movie SET title='x' WHERE movie_id=%s", (ID_BASE,))
        # Corrupt each independent ownership signal using only the fixture administrator.
        sql(admin, "INSERT INTO Demo_Movie_State(movie_id) VALUES(%s)", (ID_BASE,))
        marked = ID_BASE+2
        sql(admin, "INSERT INTO Movie(movie_id,title,app_owned) VALUES(%s,'Marker only',1)", (marked,))
        for i in (ID_BASE, marked, 7):
            for verb, fields in (("update", "title"), ("delete", "")):
                denied(w, CALL, (verb, i, 1, fields, "X", None, None, None), (31001,))
            assert repo.read(i) is None
        assert sql(admin,"SELECT title FROM Movie WHERE movie_id=%s",(ID_BASE,)) == [("Imported",)]
        print("Direct DML, marker/registry forgery, imported edits and reader mutations rejected.")

    i = repo.create({"title": "First", "release_date": "2000-02-29",
                     "budget": 2**63-1, "vote_average": Decimal("0.125")})
    assert state(i) == [("First", 1, 0, 0)]
    row = repo.read(i)
    assert (row["budget"],row["release_date"],row["vote_average"]) == (2**63-1,date(2000,2,29),Decimal("0.125"))
    assert repo.update(i,1,{"budget":None, "title":"Second"}) == 2
    assert state(i) == [("Second",2,0,0)] and repo.read(i)["budget"] is None
    # Duplicate Movie PK after a successful registry INSERT must undo the reservation.
    with patch("app.demo_movies.randbits", return_value=2):
        expect(DemoConflict,lambda:repo.create({"title":"Collision"}))
    assert state(marked) == [] and sql(admin,"SELECT title FROM Movie WHERE movie_id=%s",(marked,)) == [("Marker only",)]
    sql(admin,"INSERT INTO Genre(genre_id,name) VALUES(1,'Fixture')")
    sql(admin,"INSERT INTO Movie_Genre(movie_id,genre_id) VALUES(%s,1)",(i,))
    expect(DemoConflict, lambda:repo.delete(i,2))
    assert state(i) == [("Second",2,0,0)]
    assert sql(admin,"SELECT genre_id FROM Movie_Genre WHERE movie_id=%s",(i,)) == [(1,)]
    with writer() as w:
        sql(w,"SET foreign_key_checks=0")
        denied(w,CALL,("delete",i,2,"",None,None,None,None),(31003,))
    sql(admin,"DELETE FROM Movie_Genre WHERE movie_id=%s",(i,))
    assert repo.delete(i,2) == 3 and state(i) == [(None,3,0,1)] and repo.read(i) is None
    with patch("app.demo_movies.randbits", return_value=i-ID_BASE):
        expect(DemoConflict, lambda:repo.create({"title":"Resurrection"}))
    expect(NotOwned, lambda:repo.update(i,2,{"title":"Late"}))
    assert state(i) == [(None,3,0,1)]
    print("Exact fields, commit, duplicate rollback, FK restriction and permanent tombstone passed.")

    capped = repo.create({"title": "Before failed registry increment"})
    sql(admin, "UPDATE Demo_Movie_State SET revision=%s WHERE movie_id=%s", (2**63-1, capped))
    expect(DemoConflict, lambda: repo.update(capped, 2**63-1, {"title": "Must roll back"}))
    assert state(capped) == [("Before failed registry increment", 2**63-1, 0, 0)]
    print("Late revision CHECK failure rolled back the Movie update.")
    concurrent_checks(admin, writer, repo, state, expect)
    lost_ack_check(writer, state, expect)
    discovery_checks(admin, repo)


def discovery_checks(admin, repo):
    with admin.cursor() as cur:
        views = (ROOT / "sql/views/analytics_views.sql").read_text()
        install(cur, views.replace("USE `movie_industry_db`;", ""))
    # Give the imported-like movie one label in each dimension.
    sql(admin, "UPDATE Movie SET release_date='2020-01-01', vote_count=150, vote_average=8, revenue=100 WHERE movie_id=7")
    for lookup, relation, key in (("Genre","Movie_Genre","genre_id"), ("Country","Movie_Country","country_id"),
                                  ("Language","Movie_Language","language_id"),
                                  ("Production_Company","Movie_Company","company_id")):
        sql(admin, f"INSERT INTO {lookup}({key},name) VALUES(11,'Sample')")
        sql(admin, f"INSERT INTO {relation} (movie_id,{key}) VALUES(7,11)")
    def snapshot():
        views = ("v_genre_year_analytics", "v_company_analytics", "v_country_analytics", "v_spoken_language_analytics")
        return ([sql(admin, f"SELECT * FROM {v} ORDER BY 1") for v in views],
                sql(admin, TOP_RATED, (0,100,20)), sql(admin, HIGHEST_REVENUE, (20,)),
                sql(admin, GENRE_DATE_QUERY + " ORDER BY m.movie_id", (11,)))
    before = snapshot()
    demo = repo.create({"title":"Fixture impact check", "release_date":"2020-05-05", "budget":123, "vote_average":10})
    assert sql(admin, TITLE_PREFIX_QUERY, ("Fixture impact%",20))[0][0] == demo
    assert snapshot() == before
    assert sql(admin, """SELECT movie_count,budget_known_movie_count,total_reported_budget
        FROM v_financial_year_analytics WHERE release_year=2020""") == [(2,1,123)]
    repo.delete(demo,1)
    assert sql(admin, """SELECT movie_count,budget_known_movie_count,total_reported_budget
        FROM v_financial_year_analytics WHERE release_year=2020""") == [(1,0,None)]
    print("Fixture: title search and financial/year changed; other four views, genre filter and rankings matched.")


def concurrent_checks(admin, writer, repo, state, expect):
    movie_id = repo.create({"title":"Before"})
    edit = ("update", movie_id, 1, "title", "Winner", None, None, None)
    with writer() as first, ThreadPoolExecutor(max_workers=1) as pool:
        first.start_transaction()
        sql(first,CALL,edit)
        pending = pool.submit(repo.update,movie_id,1,{"title":"Stale"})
        end = time.monotonic()+4
        while not sql(admin, "SELECT 1 FROM performance_schema.data_lock_waits LIMIT 1"):
            if pending.done():
                pending.result()
            if time.monotonic() > end:
                raise AssertionError("Expected a visible InnoDB lock wait.")
            time.sleep(.02)
        assert state(movie_id) == [("Before",1,0,0)]
        first.commit()
        expect(DemoConflict,lambda:pending.result(timeout=5))
    assert state(movie_id) == [("Winner",2,0,0)]
    # A timeout rolls back even a previous successful CALL in the same transaction.
    other = repo.create({"title":"Other"})
    with writer() as holder, writer() as waiter:
        sql(holder,CALL,("update",movie_id,2,"title","Held",None,None,None))
        sql(waiter,"SET innodb_lock_wait_timeout=1")
        sql(waiter,CALL,("update",other,1,"title","Must roll back",None,None,None))
        err = expect(mysql.Error, lambda:sql(waiter,CALL,("delete",movie_id,2,"",None,None,None,None)))
        assert err.errno == 1205
        waiter.commit()
        holder.rollback()
    assert state(movie_id) == [("Winner",2,0,0)] and state(other) == [("Other",1,0,0)]
    assert repo.update(movie_id,2,{"title":"Recovered"}) == 3
    print("Observed InnoDB lock wait, one winning update, stale rejection, 1205 rollback and recovery.")

    barrier = threading.Barrier(2, timeout=4)
    def opposite_order(pair):
        with writer() as w:
            try:
                for step,(key,revision) in enumerate(pair):
                    sql(w,CALL,("update",key,revision,"title","Deadlock survivor",None,None,None))
                    if step == 0:
                        barrier.wait()
                w.commit()
                return 0
            except mysql.Error as exc:
                w.rollback()
                return exc.errno
    pair = [(movie_id,3),(other,1)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(opposite_order,[pair,pair[::-1]]))
    assert sorted(outcomes) == [0,1213], outcomes
    assert state(movie_id)==[("Deadlock survivor",4,0,0)] and state(other)==[("Deadlock survivor",2,0,0)]
    print("Opposite lock order produced one 1213 victim and one complete commit.")


def lost_ack_check(writer, state, expect):
    def connect():
        cn = writer()
        real_commit = cn.commit
        def lose_reply(*args, **kwargs):
            # At the connector's receive boundary COMMIT is already on the wire.
            end = time.monotonic()+4
            while not state(ID_BASE+9):
                if time.monotonic()>end:
                    raise AssertionError("Commit was not observed.")
                time.sleep(.02)
            cn._socket.close_connection()
            raise mysql.OperationalError("Test discarded COMMIT reply")
        def commit_without_ack():
            with patch.object(cn._socket, "recv", side_effect=lose_reply):
                real_commit()
        cn.commit = commit_without_ack
        return cn
    with patch("app.demo_movies.randbits",return_value=9):
        err = expect(CommitUnconfirmed,lambda:DemoMovies(connect).create({"title":"Lost acknowledgement"}))
    assert err.movie_id == ID_BASE+9 and state(err.movie_id) == [("Lost acknowledgement",1,0,0)]
    assert DemoMovies(writer).read(err.movie_id)["revision"] == 1
    print("Unacknowledged real COMMIT reconciled by ID at revision 1; no replay.")


if __name__ == "__main__":
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit("Use unoptimized Python and pass the local MySQL 8.4 mysqld executable.")
    with sandbox(Path(sys.argv[1]).resolve(strict=True)) as (admin, options):
        check(admin,options)
