"""Read-only activation checks for the explicitly requested local Option B launcher."""

import atexit
from functools import partial

import mysql.connector
from pymongo import MongoClient
from pymongo.errors import OperationFailure, PyMongoError

from .db import DatabaseConfigurationError, get_mongodb, get_mysql
from .demo_ui import configure_demo


def activate_demo(app):
    cfg = app.config
    if (cfg["MYSQL_HOST"] not in {"127.0.0.1", "localhost"} or cfg["MYSQL_USER"] != "movie_app"
            or cfg["MYSQL_DATABASE"] != "movie_industry_db" or cfg["MONGODB_DATABASE"] != "movie_industry_db"
            or not all(cfg[k] for k in ("DEMO_MYSQL_WRITER_PASSWORD", "DEMO_MYSQL_SYNC_PASSWORD",
                                        "DEMO_MONGO_SYNC_PASSWORD"))):
        raise ValueError("Check the local catalogue and three dedicated demo credentials.")
    client = None
    try:
        options = dict(host=cfg["MYSQL_HOST"], port=int(cfg["MYSQL_PORT"]), database="movie_demo",
                       autocommit=False, connection_timeout=3, read_timeout=5, write_timeout=5,
                       charset="utf8mb4", allow_local_infile=False)
        writer = partial(mysql.connector.connect, **options, user="movie_demo_writer",
                         password=cfg["DEMO_MYSQL_WRITER_PASSWORD"])
        worker = partial(mysql.connector.connect, **options, user="movie_demo_sync",
                         password=cfg["DEMO_MYSQL_SYNC_PASSWORD"])
        mongo = dict(host="127.0.0.1", port=int(cfg["DEMO_MONGO_PORT"]), directConnection=True,
                     serverSelectionTimeoutMS=2000, socketTimeoutMS=3000, connectTimeoutMS=2000)
        with app.app_context():
            catalogue = get_mongodb()
            with get_mysql().cursor() as cur:
                cur.execute("SELECT CURRENT_USER(), DATABASE(), @@server_uuid")
                identity, schema, server = cur.fetchone()
                if identity.split("@")[0] != "movie_app" or schema != "movie_industry_db":
                    raise ValueError("Unexpected SQL catalogue identity.")
            for account, factory, view in (("movie_demo_writer", writer, "Demo_Movie"),
                                           ("movie_demo_sync", worker, "Demo_Sync_State")):
                with factory() as cn, cn.cursor() as cur:
                    cur.execute("SELECT CURRENT_USER(), DATABASE(), @@server_uuid")
                    if cur.fetchone() != (account + "@localhost", "movie_demo", server):
                        raise ValueError("Unexpected demo SQL identity.")
                    cur.execute("SELECT movie_id FROM " + view + " LIMIT 0")
                    cur.fetchall()
            catalogue_process = catalogue.client.admin.command("hello")["topologyVersion"]["processId"]
            catalogue.movies.find_one({"_id": -1}, {"_id": 1})
        # Establish separation and access control before presenting the sync password.
        with MongoClient(**mongo) as anonymous:
            if anonymous.admin.command("hello")["topologyVersion"]["processId"] == catalogue_process:
                raise ValueError("Use a separate MongoDB process for demo writes.")
            try:
                anonymous.movie_demo.demo_profiles.find_one({"_id": -1}, {"_id": 1})
            except OperationFailure as exc:
                if exc.code != 13:
                    raise
            else:
                raise ValueError("Enable authorization on the dedicated MongoDB instance.")
        client = MongoClient(**mongo, username="movie_demo_sync", password=cfg["DEMO_MONGO_SYNC_PASSWORD"],
                             authSource="movie_demo", maxPoolSize=5)
        db = client.movie_demo
        info = db.command("connectionStatus", showPrivileges=True)["authInfo"]
        expected = {"db": "movie_demo", "collection": "demo_profiles"}
        allowed = info["authenticatedUserPrivileges"]
        if (info["authenticatedUsers"] != [{"user": "movie_demo_sync", "db": "movie_demo"}]
                or len(allowed) != 1 or allowed[0]["resource"] != expected
                or set(allowed[0]["actions"]) != {"find", "insert", "update"}):
            raise ValueError("Check the demo MongoDB identity and collection privileges.")
        if "demo_profiles" not in db.list_collection_names(authorizedCollections=True):
            raise ValueError("Provision the validated demo_profiles collection first.")
        configure_demo(app, writer, worker, db, catalogue=catalogue)
    except (DatabaseConfigurationError, mysql.connector.Error, PyMongoError, KeyError, ValueError, OverflowError):
        if client is not None:
            client.close()
        raise ValueError("Demo activation refused. Check targets, identities, grants and provisioning.") from None
    atexit.register(client.close)
    app.config["DEMO_WRITES_ENABLED"] = True
