"""Exercise real Flask forms against disposable native servers, or serve them locally."""

import argparse
from html.parser import HTMLParser
import os
from pathlib import Path
import socket
import tempfile

from bson import Decimal128, Int64, json_util
from pymongo import MongoClient

from verify_demo_sync import ROOT, SCHEMA, sandbox, mongo_sandbox, install_sql, sql
from app import create_app
from app.demo_ui import configure_demo


class HiddenInputs(HTMLParser):
    def __init__(self, response):
        super().__init__()
        assert response.status_code == 200
        self.fields = {}
        self.feed(response.get_data(as_text=True))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("type") == "hidden":
            self.fields[attrs["name"]] = attrs["value"]


def check(response, code, phrase):
    assert response.status_code == code, (response.status_code, code)
    assert phrase in response.get_data(as_text=True), phrase


def seed(db):
    db.create_collection("demo_profiles", validator=json_util.loads(
        (ROOT / "mongodb/validators/demo_profiles.json").read_text()),
        validationLevel="strict", validationAction="error")
    db.movies.insert_one({"_id": Int64(7), "title": "Imported"})


def association_plans(admin):
    for dimension in ("Country", "Language"):
        key, table = dimension.lower() + "_id", "Movie_" + dimension
        for name, source in (
            ("all", f"{table} j"),
            ("imported", f"{table} j JOIN Movie m ON m.movie_id=j.movie_id WHERE m.app_owned=FALSE"),
        ):
            plan = sql(admin, f"EXPLAIN FORMAT=TREE SELECT j.{key},COUNT(*) FROM {source} GROUP BY j.{key}")[0][0]
            print(f"{dimension} {name} (synthetic estimate):", " ".join(plan.split()))


def exercise(app, admin, repo, mongod, directory, port):
    http = app.test_client()
    base = "/demo-movies"
    form = lambda path: HiddenInputs(http.get(path)).fields
    with mongo_sandbox(mongod, directory, port) as db:
        seed(db)
        check(http.get(base), 200, "No demo movies")
        create = form(base + "/new")
        fields = dict(create, title="First demo", release_date="2000-02-29",
                      budget=str(2**63 - 1), vote_average="0.125", movie_id="7")
        check(http.post(base + "/new", data=dict(fields, csrf="invalid")), 403, "Form expired")
        check(http.post(base + "/new", data=dict(fields, release_date="2001-02-29")), 400, "alert-danger")
        assert not sql(admin, "SELECT movie_id FROM Demo_Movie_State")
        response = http.post(base + "/new", data=fields)
        assert response.status_code == 303
        path = response.location
        i = int(path.rsplit("/", 1)[1])
        assert i >= 2**62
        state = lambda: sql(admin, "SELECT revision,synced_revision,is_deleted FROM Demo_Movie_State WHERE movie_id=%s", (i,))[0]
        assert state() == (1, 1, 0) and repo.read(i)["title"] == "First demo"
        doc = db.demo_profiles.find_one({"_id": i})
        assert doc["financials"]["budget"] == 2**63 - 1 and doc["ratings"]["vote_average"] == Decimal128("0.125")
        check(http.get(path), 200, "Verified profile revision 1")
        check(http.get(base), 200, "First demo")
        check(http.post(base + "/new", data=fields), 409, "already used")
        assert sql(admin, "SELECT COUNT(*) FROM Demo_Movie_State") == [(1,)]
        edit = dict(form(path + "/edit"), title="Second demo", vote_average="0")
        assert http.post(path + "/edit", data=edit).status_code == 303
        check(http.get(path), 200, "Verified profile revision 2")
        check(http.post(path + "/edit", data=edit), 409, "Stale edit form")
        assert state() == (2, 2, 0)
        doc = db.demo_profiles.find_one({"_id": i})
        assert doc["title"] == "Second demo" and doc["release_date"] is None
        assert doc["financials"]["budget"] is None and doc["ratings"]["vote_average"] == Decimal128("0.000")
        edit = dict(form(path + "/edit"), title="Saved during outage")
    # Same Flask session and same database handles; mongod is actually stopped.
    assert http.post(path + "/edit", data=edit).status_code == 303
    page = http.get(path)
    check(page, 200, "Synchronisation needs attention")
    check(page, 200, "Pending synchronisation")
    assert state() == (3, 2, 0) and repo.read(i)["title"] == "Saved during outage"
    with mongo_sandbox(mongod, directory, port) as db:
        retry = {"csrf": create["csrf"]}
        assert http.post(path + "/reconcile", data=retry).status_code == 303
        check(http.get(path), 200, "Verified profile revision 3")
        assert state() == (3, 3, 0)
        sync = app.extensions["demo_services"][1]
        delayed = sync.state(i)
        for action in ("edit", "delete"):
            check(http.post(f"{base}/7/{action}", data=dict(edit, confirm="delete")), 404, "unavailable")
        deletion = form(path + "/delete")
        check(http.post(path + "/delete", data=deletion), 400, "Confirm deletion")
        deletion["confirm"] = "delete"
        check(http.post(path + "/delete", data=dict(deletion, revision="1")), 409, "Stale deletion form")
        sql(admin, "INSERT INTO Genre(genre_id,name) VALUES(1,'Fixture')")
        sql(admin, "INSERT INTO Movie_Genre(movie_id,genre_id) VALUES(%s,1)", (i,))
        check(http.post(path + "/delete", data=deletion), 409, "relationships")
        assert state() == (3, 3, 0)
        sql(admin, "DELETE FROM Movie_Genre WHERE movie_id=%s", (i,))
        assert http.post(path + "/delete", data=deletion).status_code == 303
        check(http.get(path), 200, "Deleted movie")
        assert state() == (4, 4, 1) and repo.read(i) is None
        assert "ahead" in sync._process(delayed)["status"]
        tombstone = db.demo_profiles.find_one({"_id": i})
        assert tombstone["is_deleted"] and tombstone["revision"] == 4 and "title" not in tombstone
        assert sql(admin, "SELECT title,app_owned FROM Movie WHERE movie_id=7") == [("Imported", 0)]
        assert db.movies.find_one({"_id": 7}) == {"_id": Int64(7), "title": "Imported"}
        assert db.demo_profiles.find_one({"_id": 7}) is None
        association_plans(admin)
    print("PASS Flask CRUD, POST guards, duplicate and stale forms, physical outage/retry, FK rollback, tombstone and imported isolation.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mysqld", type=Path, default=Path("C:/Program Files/MySQL/MySQL Server 8.4/bin/mysqld.exe"))
    parser.add_argument("--mongod", type=Path)
    parser.add_argument("--serve", action="store_true", help="serve a fresh disposable demo at 127.0.0.1:5002 until Ctrl+C")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use unoptimised Python; sandbox identity assertions are required.")
    mongo_root = Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs/INF2003-MongoDB"
    mongod = args.mongod or next(iter(sorted(mongo_root.glob("*/bin/mongod.exe"), reverse=True)), None)
    if not mongod or not mongod.is_file() or not args.mysqld.is_file():
        parser.error("Supply local server executable paths with --mysqld and --mongod.")
    with sandbox(args.mysqld.resolve()) as (admin, options):
        repo, worker = install_sql(admin, options)
        with tempfile.TemporaryDirectory(prefix="inf2003-4d3-mongo-") as temp:
            directory = Path(temp).resolve()
            assert directory.parent == Path(tempfile.gettempdir()).resolve()
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            with MongoClient("127.0.0.1", port, directConnection=True, serverSelectionTimeoutMS=1500) as client:
                app = create_app() if args.serve else create_app({"TESTING": True})
                configure_demo(app, repo.connect, worker, client[SCHEMA])
                app.config["DEMO_WRITES_ENABLED"] = True
                if args.serve:
                    with mongo_sandbox(mongod.resolve(), directory, port) as db:
                        seed(db)
                        print("Demo movies: http://127.0.0.1:5002/demo-movies", flush=True)
                        app.run(host="127.0.0.1", port=5002, debug=False, use_reloader=False, load_dotenv=False)
                else:
                    exercise(app, admin, repo, mongod.resolve(), directory, port)


if __name__ == "__main__":
    main()
