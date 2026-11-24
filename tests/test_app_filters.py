"""Focused genre/date discovery tests; no live databases or fixture writes."""

from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from bson import Int64
import mysql.connector

from app import create_app
from app.filters import GENRES_QUERY, filter_movies, validate_filters
from app.movies import InvalidSearch


class MovieFilterTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "MYSQL_USER": "test-account",
                               "MYSQL_PASSWORD": "secret-sentinel"})
        self.client = self.app.test_client()
        self.connect_patch = patch("app.db.mysql.connector.connect")
        self.connect = self.connect_patch.start()
        self.addCleanup(self.connect_patch.stop)
        self.mongo_patch = patch("app.db.MongoClient")
        self.mongo = self.mongo_patch.start()
        self.addCleanup(self.mongo_patch.stop)
        self.addCleanup(self.app.extensions["mongodb"].close)
        self.cursor = self.connect.return_value.cursor.return_value.__enter__.return_value
        self.genres = [{"genre_id": 19, "name": "Action"}, {"genre_id": 42, "name": "action"}]
        self.movies = [{"movie_id": 9007199254740993, "title": "Example", "release_date": date(2010, 7, 15),
                        "vote_average": Decimal("8.364"), "vote_count": 0}]
        self.cursor.fetchall.side_effect = [self.genres, self.movies]

    def tearDown(self):
        self.connect.return_value.commit.assert_not_called()

    def test_idle_page_populates_ids_and_case_sensitive_labels_without_movie_query(self):
        response = self.client.get("/movies/filter")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'value="19" >Action</option>', response.data)
        self.assertIn(b'value="42" >action</option>', response.data)
        self.assertIn(b"Choose a genre above", response.data)
        self.cursor.execute.assert_called_once_with(GENRES_QUERY)
        self.mongo.assert_not_called()

    def test_bound_dates_id_order_limit_and_votes_projection(self):
        response = self.client.get("/movies/filter?genre_id=19&release_start=2010-01-01&release_end=2021-01-01&limit=9999")
        self.assertEqual(response.status_code, 200)
        query, params = self.cursor.execute.call_args.args
        self.assertEqual(params, (19, date(2010, 1, 1), date(2021, 1, 1), 20))
        for clause in ("g.genre_id = %s", "m.release_date >= %s", "m.release_date < %s",
                       "m.vote_count", "ORDER BY m.release_date DESC, m.movie_id DESC LIMIT %s"):
            self.assertIn(clause, query)
        self.assertNotIn("2010-01-01", query)
        self.assertNotIn("Action", query)
        self.assertIn("MAX_EXECUTION_TIME(5000)", query)
        self.connect.return_value.cursor.assert_called_with(dictionary=True, read_timeout=6)
        self.assertIn(b'value="19" selected', response.data)
        self.assertIn(b"8.364", response.data)
        self.assertIn(b">0</dd>", response.data)

    def test_stage2_select_contract_with_documented_id_projection_and_null_changes(self):
        with self.app.app_context():
            filter_movies("19", "2010-01-01", "2021-01-01")
        query = self.cursor.execute.call_args.args[0]
        original = (Path(__file__).resolve().parents[1] / "sql/queries/movies_by_genre_date.sql").read_text()
        original = original.split("PREPARE movies_by_genre_date FROM '")[1].split("';")[0]
        expected = original.replace("?", "%s").replace("g.name = %s", "g.genre_id = %s")
        expected = expected.replace("m.vote_average, m.popularity", "m.vote_average, m.popularity, m.vote_count, m.poster_path")
        actual = re.sub(r"/\*\+.*?\*/", "", query).replace("AND m.release_date IS NOT NULL", "")
        self.assertEqual(" ".join(actual.split()), " ".join(expected.split()))

    def test_optional_date_bounds_keep_null_dates_excluded(self):
        for start, end, params in (("", "", (19, 20)), ("2010-01-01", "", (19, date(2010, 1, 1), 20)),
                                   ("", "2021-01-01", (19, date(2021, 1, 1), 20))):
            with self.subTest(start=start, end=end), self.app.app_context():
                self.cursor.fetchall.side_effect = None
                self.cursor.fetchall.return_value = []
                filter_movies("19", start, end)
                query, bound = self.cursor.execute.call_args.args
                self.assertEqual(bound, params)
                self.assertIn("m.release_date IS NOT NULL", query)
                self.assertEqual("m.release_date >= %s" in query, bool(start))
                self.assertEqual("m.release_date < %s" in query, bool(end))

    def test_blank_filter_repository_never_connects(self):
        with self.app.app_context():
            self.assertEqual(filter_movies(""), [])
        self.connect.assert_not_called()

    def test_missing_genre_with_dates_rejected_before_any_connection(self):
        response = self.client.get("/movies/filter?release_start=2010-01-01")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose a genre", response.data)
        self.assertIn(b'href="/movies/filter">Reload genre choices', response.data)
        self.assertNotIn(b'<select', response.data)
        self.connect.assert_not_called()

    def test_empty_genre_lookup_offers_a_working_alternative(self):
        self.cursor.fetchall.side_effect = [[]]
        response = self.client.get("/movies/filter")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'href="/movies">Search movies by title', response.data)
        self.assertNotIn(b'<select', response.data)
        self.cursor.execute.assert_called_once_with(GENRES_QUERY)

    def test_invalid_ids_and_injection_shapes_rejected_before_connection(self):
        for value in ("0", "-1", "01", "1 OR 1=1", "Action", "4294967296", "9" * 1000, "١"):
            with self.subTest(value=value[:20]):
                self.assertEqual(self.client.get("/movies/filter", query_string={"genre_id": value}).status_code, 400)
        self.connect.assert_not_called()

    def test_unknown_genre_does_not_run_movie_query(self):
        response = self.client.get("/movies/filter?genre_id=7")
        self.assertEqual(response.status_code, 400)
        self.cursor.execute.assert_called_once_with(GENRES_QUERY)

    def test_invalid_dates_and_reversed_or_equal_ranges_rejected_before_connection(self):
        for start, end in (("2023-02-29", ""), ("2020-13-01", ""), ("2020-1-01", ""),
                           ("0999-12-31", ""), ("20200101", ""), ("' OR 1=1", ""),
                           ("2020-01-01", "2020-01-01"), ("2021-01-01", "2020-01-01")):
            with self.subTest(start=start, end=end):
                response = self.client.get("/movies/filter", query_string={"genre_id": "19", "release_start": start, "release_end": end})
                self.assertEqual(response.status_code, 400)
        self.connect.assert_not_called()

    def test_leap_date_and_mysql_range_edges_are_validated(self):
        self.assertEqual(validate_filters("4294967295", "1000-01-01", "9999-12-31"),
                         (4294967295, date(1000, 1, 1), date(9999, 12, 31)))
        self.assertEqual(validate_filters("19", "2024-02-29")[1], date(2024, 2, 29))

    def test_empty_results_are_distinct_from_failure(self):
        self.cursor.fetchall.side_effect = [self.genres, []]
        response = self.client.get("/movies/filter?genre_id=19")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No movies match these filters", response.data)
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_result_sequence_and_twenty_row_notice(self):
        rows = [dict(self.movies[0], movie_id=50-i, title=f"Result {i:02}") for i in range(20)]
        self.cursor.fetchall.side_effect = [self.genres, rows]
        response = self.client.get("/movies/filter?genre_id=19")
        self.assertEqual(response.data.count(b"data-movie-id="), 20)
        self.assertIn(b"Only the first 20 are shown", response.data)
        self.assertLess(response.data.index(b"Result 00"), response.data.index(b"Result 01"))

    def test_filter_profile_handoff_and_back_link_preserve_context(self):
        response = self.client.get("/movies/filter?genre_id=19&release_start=2010-01-01&release_end=2021-01-01")
        self.assertIn(b'/movies/9007199254740993?genre_id=19&amp;release_start=2010-01-01&amp;release_end=2021-01-01', response.data)
        mongo_db = self.mongo.return_value.__getitem__.return_value
        mongo_db.movies.find_one.return_value = {"_id": Int64(9007199254740993), "title": "Example"}
        self.connect.reset_mock()
        response = self.client.get("/movies/9007199254740993?genre_id=19&release_start=2010-01-01&release_end=2021-01-01")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'/movies/filter?genre_id=19&amp;release_start=2010-01-01&amp;release_end=2021-01-01', response.data)
        self.assertIn(b"Back to filter results", response.data)
        self.connect.assert_not_called()
        mongo_db.movies.find_one.assert_called_once_with({"_id": Int64(9007199254740993)}, max_time_ms=2000)

    def test_error_profile_retains_filter_context_and_invalid_context_is_discarded(self):
        self.assertIn(b'/movies/filter?genre_id=19', self.client.get('/movies/0?genre_id=19').data)
        response = self.client.get('/movies/0?genre_id=https://evil.invalid&release_start=' + 'x'*1000)
        self.assertIn(b'/movies?q=', response.data)
        self.assertNotIn(b'evil.invalid', response.data)
        self.connect.assert_not_called()

    def test_dataset_text_is_escaped(self):
        self.genres[0]["name"] = '<script>alert("x")</script>'
        self.movies[0]["title"] = '<img src=x onerror="alert(1)">'
        response = self.client.get("/movies/filter?genre_id=19")
        self.assertNotIn(b"<script>", response.data)
        self.assertNotIn(b"<img src=x", response.data)
        self.assertIn(b"&lt;script&gt;", response.data)

    def test_configuration_connection_query_and_timeout_errors_are_safe(self):
        self.app.config["MYSQL_PASSWORD"] = ""
        response = self.client.get("/movies/filter")
        self.assertEqual(response.status_code, 503)
        self.connect.assert_not_called()
        self.app.config["MYSQL_PASSWORD"] = "secret-sentinel"
        self.connect.side_effect = mysql.connector.Error("secret-sentinel", errno=1045)
        response = self.client.get("/movies/filter")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b"secret-sentinel", response.data)
        self.connect.side_effect = None
        for error in (mysql.connector.Error("secret-sentinel", errno=1142),
                      mysql.connector.Error("secret-sentinel", errno=3024),
                      mysql.connector.errors.ReadTimeoutError("secret-sentinel")):
            with self.subTest(error=type(error).__name__):
                self.cursor.fetchall.side_effect = [self.genres]
                self.cursor.execute.side_effect = [None, error]
                response = self.client.get("/movies/filter?genre_id=19")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn(b"secret-sentinel", response.data)
                self.assertNotIn(b"No movies match", response.data)
                self.connect.return_value.close.assert_called()
                self.connect.return_value.cursor.return_value.__exit__.assert_called()

    def test_write_methods_rejected(self):
        for method in ("post", "put", "patch", "delete"):
            self.assertEqual(getattr(self.client, method)("/movies/filter").status_code, 405)
        self.connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
