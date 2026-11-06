"""Explicit, bounded projection of committed SQL demo state into demo_profiles."""

from datetime import datetime, time, timezone

from bson import BSON, Decimal128, Int64
from mysql.connector import Error as MySQLError
from pymongo import ReadPreference, WriteConcern, timeout
from pymongo.errors import DuplicateKeyError, PyMongoError

from .demo_movies import ID_BASE, INT64_MAX

SHARED = ("title", "release_date", "financials.budget", "ratings.vote_average")
MISSING = object()


class SyncConflict(Exception):
    """Operator-visible inconsistency. Do not acknowledge this projection."""


def _shared(row):
    released = row["release_date"]
    return {
        "title": row["title"],
        "release_date": datetime.combine(released, time.min, timezone.utc) if released else None,
        "financials.budget": Int64(row["budget"]) if row["budget"] is not None else None,
        "ratings.vote_average": Decimal128(row["vote_average"]) if row["vote_average"] is not None else None,
    }


def _at(document, path):
    value = document
    for key in path.split("."):
        if not isinstance(value, dict) or key not in value:
            return MISSING
        value = value[key]
    return value


def _matches(document, fields, deleted):
    for path in SHARED:
        actual = _at(document, path)
        if deleted:
            if actual is not MISSING:
                return False
        elif actual is MISSING or BSON.encode({"v": actual}) != BSON.encode({"v": fields[path]}):
            return False
    return True


def _project(profiles, row):
    identity, revision = Int64(row["movie_id"]), Int64(row["revision"])
    deleted = bool(row["is_deleted"])
    fields = {} if deleted else _shared(row)
    header = {"revision": revision, "is_deleted": deleted}
    # Re-read after duplicate inserts or concurrent updates. Leave busy IDs
    # pending after three attempts so one record cannot monopolise a batch.
    for _ in range(3):
        doc = profiles.find_one({"_id": identity}, ["app_owned", "revision", "is_deleted", *SHARED])
        if doc is None:
            new = {"_id": identity, "app_owned": True, **header}
            if not deleted:
                new.update(title=fields["title"], release_date=fields["release_date"],
                           financials={"budget": fields["financials.budget"]},
                           ratings={"vote_average": fields["ratings.vote_average"]})
            try:
                profiles.insert_one(new)
                return "applied"
            except DuplicateKeyError:
                continue
        previous = doc.get("revision")
        if (doc.get("app_owned") is not True or type(doc["_id"]) is not Int64 or
                type(previous) is not Int64 or previous < 1 or type(doc.get("is_deleted")) is not bool):
            raise SyncConflict("invalid demo identity or version")
        if previous > revision:
            raise SyncConflict("Mongo revision ahead of SQL snapshot")
        if previous == revision:
            if deleted == doc["is_deleted"] and _matches(doc, fields, deleted):
                return "already applied"
            raise SyncConflict("equal revision with different shared content")
        if doc["is_deleted"] and not deleted:
            raise SyncConflict("active SQL state after Mongo tombstone")
        update = {"$set": {**header, **fields}}
        if deleted:
            update["$unset"] = dict.fromkeys(SHARED, "")
        result = profiles.update_one(
            {"_id": identity, "app_owned": True, "revision": previous, "is_deleted": doc["is_deleted"]}, update)
        if result.matched_count:
            return "applied"
    raise SyncConflict("concurrent projection; retry")


class DemoSync:
    """Project into the demo database, checking imported IDs through the catalogue."""

    def __init__(self, connect, database, *, catalogue=None):
        self.connect = connect
        source = database if catalogue is None else catalogue
        self.imports = source.get_collection("movies", read_preference=ReadPreference.PRIMARY)
        self.profiles = database.get_collection("demo_profiles", read_preference=ReadPreference.PRIMARY,
                                                write_concern=WriteConcern(w=1, j=True))

    def _rows(self, condition, params):
        with self.connect() as cn:
            cn.start_transaction(readonly=True, isolation_level="READ COMMITTED")
            with cn.cursor(dictionary=True) as cursor:
                cursor.execute("SELECT * FROM Demo_Sync_State " + condition, params)
                return cursor.fetchall()

    def _ack(self, row):
        with self.connect() as cn:
            cn.start_transaction()
            with cn.cursor() as cursor:
                cursor.execute("CALL demo_sync_ack(%s,%s)", (row["movie_id"], row["revision"]))
            cn.commit()

    def _process(self, row):
        identity = row["movie_id"]
        try:
            if not row["valid_owner"] or not ID_BASE <= identity <= INT64_MAX:
                raise SyncConflict("invalid MySQL ownership")
            with timeout(5):
                if self.imports.find_one({"_id": Int64(identity)}, {"_id": 1}) is not None:
                    raise SyncConflict("ID present in imported movies")
                status = _project(self.profiles, row)
            self._ack(row)
        except SyncConflict as exc:
            status = str(exc)
        except PyMongoError as exc:
            status = f"Mongo failure ({type(exc).__name__}); retry or inspect"
        except MySQLError as exc:
            status = "SQL revision changed; refresh" if exc.errno == 31101 else "SQL acknowledgement unconfirmed; retry"
        return {"movie_id": identity, "revision": row["revision"], "status": status}

    def sync_one(self, movie_id):
        if type(movie_id) is not int or not 1 <= movie_id <= INT64_MAX:
            raise ValueError("Expected a positive Int64 ID.")
        rows = self._rows("WHERE movie_id = %s", (movie_id,))
        if not rows:
            return {"movie_id": movie_id, "revision": None, "status": "no demo registry entry"}
        return self._process(rows[0])

    def state(self, movie_id):
        rows = self._rows("WHERE movie_id = %s AND valid_owner", (movie_id,))
        return rows[0] if rows else None

    def list_states(self, after_id):
        return self._rows("WHERE valid_owner AND movie_id > %s ORDER BY movie_id LIMIT 21", (after_id,))

    def visible_profile(self, row):
        if not row["valid_owner"] or row["is_deleted"] or row["revision"] != row["synced_revision"]:
            return None
        with timeout(3):
            document = self.profiles.find_one(
                {"_id": Int64(row["movie_id"]), "app_owned": True, "revision": Int64(row["revision"]),
                 "is_deleted": False}, ["revision", *SHARED])
        if document and _matches(document, _shared(row), False):
            return document
        return None

    def reconcile(self, *, after_id=0, limit=20):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Choose a batch size from 1 through 100.")
        if type(after_id) is not int or not 0 <= after_id <= INT64_MAX:
            raise ValueError("Invalid continuation ID.")
        rows = self._rows("WHERE movie_id > %s AND revision > synced_revision ORDER BY movie_id LIMIT %s",
                          (after_id, limit))
        return [self._process(row) for row in rows]
