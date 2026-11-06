"""Lazy driver connections and bounded, read-only health probes."""

import atexit
from threading import Lock

import mysql.connector
from flask import current_app, g
from pymongo import MongoClient, timeout
from pymongo.errors import ConfigurationError, InvalidName, OperationFailure, PyMongoError


class DatabaseConfigurationError(ValueError):
    """Carries only an application-written message, never a driver exception."""


def get_mysql():
    """Reuse one connection within a request; teardown closes it, even on failure."""
    if "mysql_connection" not in g:
        config = current_app.config
        if not config["MYSQL_USER"] or not config["MYSQL_PASSWORD"]:
            raise DatabaseConfigurationError(
                "Set MYSQL_USER and MYSQL_PASSWORD in the environment or local .env using your "
                "authorised application credentials, then restart Flask. "
                "The movie_stage1b CLI login path is not used by Python."
            )
        try:
            port = int(config["MYSQL_PORT"])
            if not 1 <= port <= 65535:
                raise ValueError
        except (TypeError, ValueError):
            raise DatabaseConfigurationError("Set MYSQL_PORT to an integer from 1 to 65535.") from None
        if not config["MYSQL_HOST"] or not config["MYSQL_DATABASE"]:
            raise DatabaseConfigurationError("Set MYSQL_HOST and MYSQL_DATABASE, then restart Flask.")
        g.mysql_connection = mysql.connector.connect(
            host=config["MYSQL_HOST"], port=port, database=config["MYSQL_DATABASE"],
            user=config["MYSQL_USER"], password=config["MYSQL_PASSWORD"],
            connection_timeout=3, read_timeout=3, write_timeout=3,
            charset="utf8mb4", autocommit=False, allow_local_infile=False,
        )
    return g.mysql_connection


def close_mysql(exception=None):
    connection = g.pop("mysql_connection", None)
    if connection is not None:
        try:
            connection.close()
        except mysql.connector.Error:
            # A dropped socket must not replace an otherwise valid HTTP response.
            current_app.logger.warning("MySQL connection cleanup failed; connection discarded.")


class MongoConnection:
    """One thread-safe pooled client per app/process, created only when needed."""

    def __init__(self):
        self.client = None
        self.lock = Lock()

    def get_database(self):
        config = current_app.config
        if not config["MONGODB_URI"] or not config["MONGODB_DATABASE"]:
            raise DatabaseConfigurationError("Set MONGODB_URI and MONGODB_DATABASE, then restart Flask.")
        with self.lock:
            if self.client is None:
                self.client = MongoClient(
                    config["MONGODB_URI"], connect=False,
                    serverSelectionTimeoutMS=3000, connectTimeoutMS=3000,
                    socketTimeoutMS=3000, waitQueueTimeoutMS=3000,
                    maxPoolSize=5, minPoolSize=0, appname="INF2003-Stage4",
                )
                atexit.register(self.close)
            return self.client[config["MONGODB_DATABASE"]]

    def close(self):
        """Called at process exit; also available for explicit test/host cleanup."""
        with self.lock:
            if self.client is not None:
                self.client.close()
                self.client = None
                atexit.unregister(self.close)


def get_mongodb():
    return current_app.extensions["mongodb"].get_database()


def init_app(app):
    app.teardown_appcontext(close_mysql)
    app.extensions["mongodb"] = MongoConnection()


def result(name, status, message):
    return {"name": name, "status": status, "message": message}


def check_mysql():
    try:
        with get_mysql().cursor() as cursor:
            cursor.execute("SELECT 1")
            if cursor.fetchone() != (1,):
                return result("MySQL", "unavailable", "The connection probe returned an unexpected result.")
        return result("MySQL", "ok", "Connection verified with SELECT 1.")
    except DatabaseConfigurationError as exc:
        return result("MySQL", "configuration_required", str(exc))
    except mysql.connector.Error as exc:
        if exc.errno in (1044, 1045, 1698):
            message = "Access denied. Check the supplied account, password and existing database access."
        elif exc.errno == 1049:
            message = "Database not found. Check MYSQL_DATABASE against the existing deployment."
        else:
            message = "Connection failed. Check MySQL84 is running and MYSQL_HOST / MYSQL_PORT are correct."
        return result("MySQL", "unavailable", message)


def check_mongodb():
    try:
        with timeout(3):
            response = get_mongodb().command("ping")
        if response.get("ok") != 1:
            return result("MongoDB", "unavailable", "The ping returned an unexpected result.")
        return result("MongoDB", "ok", "Connection verified with ping.")
    except DatabaseConfigurationError as exc:
        return result("MongoDB", "configuration_required", str(exc))
    except (ConfigurationError, InvalidName, ValueError):
        return result("MongoDB", "configuration_required", "Check MONGODB_URI and MONGODB_DATABASE, then restart Flask.")
    except OperationFailure:
        return result("MongoDB", "unavailable", "Ping was rejected. Check any URI credentials and existing access permissions.")
    except PyMongoError:
        return result("MongoDB", "unavailable", "Connection failed. Check MONGODB_URI and restart the local MongoDB process if stopped; see docs/mongodb_setup.md.")
