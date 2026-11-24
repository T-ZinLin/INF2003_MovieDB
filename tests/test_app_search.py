"""Focused search tests; drivers are mocked, with no database writes or access."""

from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import mysql.connector

from app import create_app
from app.movies import TITLE_PREFIX_QUERY, InvalidSearch, search_movies


class MovieSearchTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "MYSQL_HOST": "127.0.0.1",
                               "MYSQL_PORT": "3306", "MYSQL_DATABASE": "test-db",
                               "MYSQL_USER": "test-account", "MYSQL_PASSWORD": "secret-sentinel"})
        self.client = self.app.test_client()
        self.connect_patch = patch("app.db.mysql.connector.connect")
        self.connect = self.connect_patch.start()
        self.addCleanup(self.connect_patch.stop)
        self.mongo_patch = patch("app.db.MongoClient")
        self.mongo = self.mongo_patch.start()
        self.addCleanup(self.mongo_patch.stop)
        self.cursor = self.connect.return_value.cursor.return_value.__enter__.return_value
        self.cursor.fetchall.return_value = []

    def tearDown(self):
        self.mongo.assert_not_called()
        self.connect.return_value.commit.assert_not_called()

    def test_empty_and_whitespace_do_not_connect(self):
        for prefix in ("", " ", "\t\n", "\u2003"):
            with self.subTest(prefix=prefix):
                response = self.client.get("/movies", query_string={"q": prefix})
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Enter a movie title prefix above", response.data)
                self.assertNotIn(b"No movies match", response.data)
        self.assertEqual(self.client.get("/movies").status_code, 200)
        self.connect.assert_not_called()

    def test_metacharacters_are_bound_as_literal_prefixes(self):
        cases = {
            "Star": "Star%", "%": "=%%", "_": "=_%", "=": "==%",
            "=_%": "===_=%%", "C:\\": "C:\\%", "a\\%_b": "a\\=%=_b%",
            "O'Brien": "O'Brien%", "Étoile": "Étoile%", " Star ": " Star %",
            "' OR 1=1 --": "' OR 1==1 --%", "%s": "=%s%",
        }
        for prefix, expected in cases.items():
            with self.subTest(prefix=prefix):
                response = self.client.get("/movies", query_string={"q": prefix})
                self.assertEqual(response.status_code, 200)
                self.cursor.execute.assert_called_with(TITLE_PREFIX_QUERY, (expected, 20))

    def test_query_keeps_stage2_projection_predicate_and_order(self):
        source = (Path(__file__).resolve().parents[1] / "sql/queries/movie_title_prefix.sql").read_text()
        original = source.split("PREPARE movie_title_prefix FROM '", 1)[1].split("';", 1)[0]
        original = original.replace("''", "'").replace("?", "%s")
        # Documented UI projection: poster thumbnails need poster_path.
        original = original.replace("m.vote_count, m.popularity", "m.vote_count, m.popularity, m.poster_path")
        query = re.sub(r"/\*\+.*?\*/", "", TITLE_PREFIX_QUERY)
        self.assertEqual(" ".join(query.split()), " ".join(original.split()))

    def test_500_character_prefix_is_accepted_without_truncation(self):
        response = self.client.get("/movies", query_string={"q": "a" * 500})
        self.assertEqual(response.status_code, 200)
        self.cursor.execute.assert_called_once_with(TITLE_PREFIX_QUERY, ("a" * 500 + "%", 20))

    def test_oversized_input_is_rejected_before_connecting(self):
        for prefix in ("a" * 501, " " * 501):
            response = self.client.get("/movies", query_string={"q": prefix})
            self.assertEqual(response.status_code, 400)
            self.assertIn(b"500 characters or fewer", response.data)
            self.assertNotIn(prefix.encode(), response.data)
        with self.app.app_context(), self.assertRaises(InvalidSearch):
            search_movies("a" * 501)
        self.connect.assert_not_called()

    def test_url_cannot_increase_result_limit(self):
        response = self.client.get("/movies?q=Star&limit=999999")
        self.assertEqual(response.status_code, 200)
        self.cursor.execute.assert_called_once_with(TITLE_PREFIX_QUERY, ("Star%", 20))

    def test_no_matches_and_search_input_are_shown(self):
        response = self.client.get("/movies?q=UnmatchedTitle")
        self.assertIn(b"No movies match", response.data)
        self.assertIn(b'value="UnmatchedTitle"', response.data)
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_result_identity_dates_precision_nulls_and_zero_are_preserved(self):
        self.cursor.fetchall.return_value = [
            {"movie_id": 9007199254740993, "title": "Star First", "release_date": date(1960, 1, 2),
             "vote_average": Decimal("8.364"), "vote_count": 1234},
            {"movie_id": 2, "title": "Star Second", "release_date": None,
             "vote_average": Decimal("0.000"), "vote_count": 0},
            {"movie_id": 3, "title": "Star Third", "release_date": None,
             "vote_average": None, "vote_count": None},
        ]
        response = self.client.get("/movies?q=Star")
        self.assertEqual(response.status_code, 200)
        for text in (b'data-movie-id="9007199254740993"', b"1960-01-02", b"8.364", b"1,234",
                     b"0.000", b">0</dd>", b"Not available"):
            self.assertIn(text, response.data)
        self.assertLess(response.data.index(b"Star First"), response.data.index(b"Star Second"))
        self.connect.return_value.close.assert_called_once()
        self.connect.return_value.cursor.return_value.__exit__.assert_called_once()

    def test_titles_and_prefix_are_html_escaped(self):
        text = '<script>alert("x")</script>'
        self.cursor.fetchall.return_value = [{"movie_id": 1, "title": text, "release_date": None,
                                              "vote_average": None, "vote_count": None}]
        response = self.client.get("/movies", query_string={"q": text})
        self.assertNotIn(b"<script>", response.data)
        self.assertIn(b"&lt;script&gt;", response.data)

    def test_full_page_does_not_claim_exact_total(self):
        self.cursor.fetchall.return_value = [
            {"movie_id": i, "title": "Star", "release_date": None, "vote_average": None, "vote_count": None}
            for i in range(20)]
        response = self.client.get("/movies?q=Star")
        self.assertIn(b"Only the first 20 are shown", response.data)
        self.assertEqual(response.data.count(b"data-movie-id="), 20)

    def test_missing_configuration_is_safe_and_homepage_works(self):
        self.app.config["MYSQL_PASSWORD"] = ""
        response = self.client.get("/movies?q=Star")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Movie search is not configured", response.data)
        self.assertNotIn(b"No movies match", response.data)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.connect.assert_not_called()

    def test_connection_errors_are_redacted(self):
        self.connect.side_effect = mysql.connector.Error("secret-sentinel", errno=1045)
        response = self.client.get("/movies?q=Star")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"temporarily unavailable", response.data)
        self.assertNotIn(b"secret-sentinel", response.data)
        self.assertNotIn(b"No movies match", response.data)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_query_errors_and_timeouts_release_resources(self):
        cases = [(mysql.connector.Error("secret-sentinel", errno=1142), b"temporarily unavailable"),
                 (mysql.connector.Error("secret-sentinel", errno=3024), b"took too long"),
                 (mysql.connector.errors.ReadTimeoutError("secret-sentinel"), b"took too long")]
        for error, message in cases:
            with self.subTest(error=type(error).__name__, errno=error.errno):
                self.connect.reset_mock()
                self.cursor.execute.side_effect = error
                response = self.client.get("/movies?q=Star")
                self.assertEqual(response.status_code, 503)
                self.assertIn(message, response.data)
                self.assertNotIn(b"secret-sentinel", response.data)
                self.connect.return_value.close.assert_called_once()
                self.connect.return_value.cursor.return_value.__exit__.assert_called_once()

    def test_search_rejects_writes(self):
        for method in ("post", "put", "patch", "delete"):
            self.assertEqual(getattr(self.client, method)("/movies?q=Star").status_code, 405)
        self.connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
