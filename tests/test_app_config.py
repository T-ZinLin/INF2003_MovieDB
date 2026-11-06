"""Local configuration tests use temporary synthetic values, never real .env."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from app.config import environment_config
import run_app


class LocalConfigurationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / ".env"
        self.path.write_text("MYSQL_USER=local-test\nMYSQL_PASSWORD='literal-${OTHER}-#-value'\n"
                             "MYSQL_PORT=3310\nUNRECOGNISED=ignored\n", encoding="utf-8")
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.file_patch = patch("app.config.LOCAL_ENV_PATH", self.path)
        self.file_patch.start()
        self.addCleanup(self.file_patch.stop)

    def test_local_file_is_loaded_without_interpolation_or_environment_mutation(self):
        before = dict(os.environ)
        config = environment_config()
        self.assertEqual(config["MYSQL_USER"], "local-test")
        self.assertEqual(config["MYSQL_PASSWORD"], "literal-${OTHER}-#-value")
        self.assertEqual(config["MYSQL_PORT"], "3310")
        self.assertNotIn("UNRECOGNISED", config)
        self.assertEqual(dict(os.environ), before)

    def test_explicit_environment_including_empty_values_wins(self):
        with patch.dict(os.environ, {"MYSQL_USER": "explicit-test", "MYSQL_PASSWORD": ""}):
            config = environment_config()
        self.assertEqual(config["MYSQL_USER"], "explicit-test")
        self.assertEqual(config["MYSQL_PASSWORD"], "")

    def test_factory_test_config_skips_file_entirely(self):
        with patch("app.config.dotenv_values") as loader:
            app = create_app({"TESTING": True, "MYSQL_USER": "test-override"})
            empty_config_app = create_app({})
        loader.assert_not_called()
        self.assertEqual(app.config["MYSQL_USER"], "test-override")
        self.assertEqual(app.config["MYSQL_PASSWORD"], "")
        self.assertEqual(empty_config_app.config["MYSQL_PASSWORD"], "")

    def test_missing_file_and_valueless_keys_use_defaults(self):
        self.path.unlink()
        self.assertEqual(environment_config()["MYSQL_USER"], "")
        self.path.write_text("MYSQL_USER\nMYSQL_PORT\n", encoding="utf-8")
        self.assertEqual(environment_config()["MYSQL_PORT"], "3306")

    def test_utf8_bom_supported_and_each_factory_reads_changes(self):
        self.path.write_text("MYSQL_USER=first\n", encoding="utf-8-sig")
        self.assertEqual(create_app().config["MYSQL_USER"], "first")
        self.path.write_text("MYSQL_USER=second\n", encoding="utf-8")
        self.assertEqual(create_app().config["MYSQL_USER"], "second")

    def test_file_settings_are_not_rendered_in_error_pages(self):
        app = create_app()
        with patch("app.db.mysql.connector.connect") as connect:
            import mysql.connector
            connect.side_effect = mysql.connector.Error("literal-${OTHER}-#-value", errno=1045)
            response = app.test_client().get("/movies?q=Star")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b"literal-${OTHER}-#-value", response.data)

    def test_launcher_busy_port_does_not_create_app_or_stop_processes(self):
        with patch("run_app.socket.socket") as socket_mock, patch("run_app.create_app") as factory, patch("builtins.print"):
            socket_mock.return_value.__enter__.return_value.bind.side_effect = OSError
            self.assertEqual(run_app.main(), 1)
            factory.assert_not_called()

    def test_launcher_disables_flask_automatic_dotenv_reload_and_debug(self):
        with patch("run_app.socket.socket"), patch("run_app.create_app") as factory:
            self.assertEqual(run_app.main(), 0)
            factory.return_value.run.assert_called_once_with(
                host="127.0.0.1", port=5000, debug=False, use_reloader=False, load_dotenv=False)

    def test_demo_launcher_fails_closed_without_dedicated_settings(self):
        app = create_app({"TESTING": True, "MYSQL_USER": "movie_app"})
        with patch("run_app.socket.socket"), patch("run_app.create_app", return_value=app), \
                patch.object(app, "run") as serve, patch("builtins.print"):
            self.assertEqual(run_app.main(demo=True), 1)
        serve.assert_not_called()
        self.assertFalse(app.config["DEMO_WRITES_ENABLED"])
        self.assertNotIn("demo_services", app.extensions)


if __name__ == "__main__":
    unittest.main()
