"""Focused Stage 4A-1 checks. No real database connections or writes."""

import os
import unittest
from unittest.mock import patch

import mysql.connector
from pymongo.errors import InvalidURI, OperationFailure, ServerSelectionTimeoutError

from app import create_app
from app.db import get_mysql


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {}, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.mysql_connect = patch("app.db.mysql.connector.connect").start()
        self.mongo_client = patch("app.db.MongoClient").start()
        self.addCleanup(patch.stopall)
        self.app = create_app({"TESTING": True})
        self.addCleanup(self.app.extensions["mongodb"].close)
        self.client = self.app.test_client()
        self.mongo_db = self.mongo_client.return_value.__getitem__.return_value
        self.mongo_db.command.return_value = {"ok": 1.0}
        self.cursor = self.mysql_connect.return_value.cursor.return_value.__enter__.return_value
        self.cursor.fetchone.return_value = (1,)

    def configure_mysql(self):
        self.app.config.update(MYSQL_USER="test_account", MYSQL_PASSWORD="secret-sentinel")

    def test_homepage_and_factory_do_not_connect(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Movie Industry", response.data)
        # Bootstrap is vendored so the layout works offline; no CDN request.
        self.assertIn(b'href="/static/vendor/bootstrap-5.3.8/bootstrap.min.css"', response.data)
        self.assertNotIn(b"cdn.jsdelivr.net", response.data)
        self.assertIn(b"/health", response.data)
        main = response.data.split(b"<main ", 1)[1].split(b"</main>", 1)[0]
        for path in ("/movies", "/movies/filter", "/rankings?ranking=top-rated",
                     "/rankings?ranking=highest-revenue"):
            self.assertIn(f'href="{path}"'.encode(), main)
        # Static dataset snapshot: shown without any database query (asserted below).
        for figure in (b"1,499,494", b"196,374", b"Production companies"):
            self.assertIn(figure, main)
        for asset in ("/static/app.css", "/static/vendor/bootstrap-5.3.8/bootstrap.min.css",
                      "/static/posters.js", "/static/loading.js", "/static/exact_values.js"):
            with self.client.get(asset) as static_response:
                self.assertEqual(static_response.status_code, 200)
        self.mysql_connect.assert_not_called()
        self.mongo_client.assert_not_called()

    def test_environment_is_read_by_each_factory(self):
        with patch.dict(os.environ, {"MYSQL_HOST": "test-host", "MYSQL_PORT": "3310",
                                    "MYSQL_USER": "test-user", "MYSQL_PASSWORD": "test-password",
                                    "MYSQL_DATABASE": "test-db", "MONGODB_DATABASE": "test-mongo",
                                    "MONGODB_URI": "mongodb://127.0.0.1:27018"}):
            app = create_app()
        for key, expected in {"MYSQL_HOST": "test-host", "MYSQL_PORT": "3310",
                              "MYSQL_USER": "test-user", "MYSQL_PASSWORD": "test-password",
                              "MYSQL_DATABASE": "test-db", "MONGODB_DATABASE": "test-mongo",
                              "MONGODB_URI": "mongodb://127.0.0.1:27018"}.items():
            self.assertEqual(app.config[key], expected)
        self.mysql_connect.assert_not_called()
        self.mongo_client.assert_not_called()

    def test_missing_credentials_do_not_prevent_mongo_check(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"MYSQL_USER and MYSQL_PASSWORD", response.data)
        self.assertIn(b"Connection verified with ping", response.data)
        self.mysql_connect.assert_not_called()
        self.mongo_db.command.assert_called_once_with("ping")
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_success_checks_only_select_one_and_ping(self):
        self.configure_mysql()
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.cursor.execute.assert_called_once_with("SELECT 1")
        self.mongo_db.command.assert_called_once_with("ping")
        self.mysql_connect.return_value.commit.assert_not_called()
        self.mysql_connect.return_value.close.assert_called_once()
        self.assertFalse(self.mysql_connect.call_args.kwargs["allow_local_infile"])

    def test_mysql_reuse_and_cleanup_on_exception(self):
        self.configure_mysql()
        with self.assertRaisesRegex(RuntimeError, "route failure"):
            with self.app.app_context():
                self.assertIs(get_mysql(), get_mysql())
                raise RuntimeError("route failure")
        self.mysql_connect.assert_called_once()
        self.mysql_connect.return_value.close.assert_called_once()

    def test_mongo_client_survives_requests_and_closes_explicitly(self):
        self.client.get("/health")
        self.client.get("/health")
        self.mongo_client.assert_called_once()
        self.mongo_client.return_value.close.assert_not_called()
        self.app.extensions["mongodb"].close()
        self.app.extensions["mongodb"].close()
        self.mongo_client.return_value.close.assert_called_once()

    def test_invalid_mysql_port_leaves_homepage_and_mongo_working(self):
        self.configure_mysql()
        for port in ("secret-sentinel", "0", "65536"):
            with self.subTest(port=port):
                self.app.config["MYSQL_PORT"] = port
                response = self.client.get("/health")
                self.assertEqual(response.status_code, 503)
                self.assertIn(b"Set MYSQL_PORT", response.data)
                self.assertNotIn(b"secret-sentinel", response.data)
                self.assertEqual(self.client.get("/").status_code, 200)
        self.mysql_connect.assert_not_called()

    def test_driver_errors_are_redacted_and_checks_are_independent(self):
        self.configure_mysql()
        errors = [mysql.connector.Error("secret-sentinel", errno=1045),
                  mysql.connector.Error("secret-sentinel", errno=1049),
                  mysql.connector.Error("secret-sentinel", errno=2003)]
        for error in errors:
            with self.subTest(errno=error.errno):
                self.mysql_connect.side_effect = error
                response = self.client.get("/health")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn(b"secret-sentinel", response.data)
                self.assertIn(b"Connection verified with ping", response.data)
        self.mysql_connect.side_effect = None
        for error in (ServerSelectionTimeoutError("secret-sentinel"),
                      OperationFailure("secret-sentinel", code=18)):
            self.mongo_db.command.side_effect = error
            response = self.client.get("/health")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(b"secret-sentinel", response.data)
            self.assertIn(b"Connection verified with SELECT 1", response.data)
            self.assertEqual(self.client.get("/").status_code, 200)

    def test_invalid_mongo_uri_does_not_break_mysql_or_homepage(self):
        self.configure_mysql()
        self.mongo_client.side_effect = InvalidURI("secret-sentinel")
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Check MONGODB_URI", response.data)
        self.assertNotIn(b"secret-sentinel", response.data)
        self.assertIn(b"Connection verified with SELECT 1", response.data)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_query_failure_still_closes_cursor_and_connection(self):
        self.configure_mysql()
        self.cursor.execute.side_effect = mysql.connector.Error("secret-sentinel")
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b"secret-sentinel", response.data)
        self.mysql_connect.return_value.cursor.return_value.__exit__.assert_called_once()
        self.mysql_connect.return_value.close.assert_called_once()

    def test_cleanup_failure_does_not_replace_response_or_leak_secret(self):
        self.configure_mysql()
        self.mysql_connect.return_value.close.side_effect = mysql.connector.Error("secret-sentinel")
        with self.assertLogs(self.app.logger, level="WARNING") as logs:
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("secret-sentinel", " ".join(logs.output))

    def test_no_write_endpoints(self):
        for path in ("/", "/health"):
            for method in ("post", "put", "patch", "delete"):
                self.assertEqual(getattr(self.client, method)(path).status_code, 405)
        self.mysql_connect.assert_not_called()
        self.mongo_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
