"""Country and language reports must agree with their Stage 2 views."""

from decimal import Decimal
import json
from pathlib import Path
import re
import sqlite3
import unittest
from unittest.mock import patch

import mysql.connector

from app import create_app
from app.analytics import ASSOCIATION_QUERIES


ROOT = Path(__file__).resolve().parents[1]
REPORTS = (
    ("country", "production_country_analysis", "v_country_analytics", "country_name"),
    ("language", "spoken_language_analysis", "v_spoken_language_analytics", "spoken_language_name"),
)


class AssociationQueryTests(unittest.TestCase):
    def test_rankings_match_original_views_including_ties_and_unlinked_labels(self):
        views = (ROOT / "sql/views/analytics_views.sql").read_text()
        for family, script, view, name in REPORTS:
            with self.subTest(family=family):
                db = sqlite3.connect(":memory:")
                self.addCleanup(db.close)
                identity = family + "_id"
                db.executescript(f"""
                    CREATE TABLE {family} ({identity} INTEGER PRIMARY KEY, name TEXT);
                    CREATE TABLE Movie (movie_id INTEGER PRIMARY KEY, release_date TEXT, popularity NUMERIC, vote_count INTEGER, status TEXT DEFAULT 'Released');
                    CREATE TABLE Movie_{family} ({identity} INTEGER, movie_id INTEGER);
                    INSERT INTO {family} VALUES (6,'F'),(5,'E'),(4,'D'),(3,'C'),(2,'B'),(1,'A');
                    INSERT INTO Movie(movie_id,release_date,popularity,vote_count) VALUES (1,'2017-01-01',NULL,1000),(2,'2018-01-01',0,1000),(3,'2019-01-01',4,1000);
                    INSERT INTO Movie_{family} VALUES (2,1),(2,2),(2,3),(3,1),(1,1);
                """)
                view_body = views.split(f"VIEW `{view}` AS", 1)[1].split(";", 1)[0]
                db.execute(f"CREATE VIEW {view} AS " + view_body)
                source = (ROOT / "sql/queries" / (script + ".sql")).read_text()
                reference = source.split(f"PREPARE {script} FROM '", 1)[1].split("';", 1)[0]
                query = re.sub(r" (?:FORCE|USE) INDEX \(\w+\)", "", ASSOCIATION_QUERIES[family]).replace("%s", "?")
                reference = re.sub(r" (?:FORCE|USE) INDEX \(\w+\)", "", reference.replace("''", "'"))
                expected = db.execute(reference, (5,)).fetchall()
                result = db.execute(query, (5,))
                self.assertEqual(result.description[1][0], name)
                rows = result.fetchall()
                self.assertEqual(rows, expected)
                self.assertEqual([row[0] for row in rows], [2, 1, 3])
                self.assertEqual(rows[0][2:], (3, 3, 0, 2, 2))
                self.assertEqual(rows[1][2:], (1, 1, 0, 0, None))


class AssociationDashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({"TESTING": True, "MYSQL_USER": "test", "MYSQL_PASSWORD": "test"}).test_client()
        self.connect = self.enterContext(patch("app.db.mysql.connector.connect"))
        self.cursor = self.connect.return_value.cursor.return_value.__enter__.return_value

    def test_landing_and_report_navigation_do_not_run_reports(self):
        paths = ["/analytics", "/analytics/company", "/analytics/financial", "/analytics/country", "/analytics/language"]
        for path in ["/analytics/reports", *paths[1:]]:
            response = self.client.get(path + "?run=yes")
            self.assertEqual(response.status_code, 200)
            for link in paths:
                self.assertIn(f'href="{link}"', response.get_data(as_text=True))
            self.assertNotIn(b"<canvas", response.data)
        self.connect.assert_not_called()
        genre = self.client.get("/analytics")
        for link in paths:
            self.assertIn(f'href="{link}"', genre.get_data(as_text=True))

    def test_submitted_report_renders_exact_values_and_safe_count_chart(self):
        for family, _, _, name in REPORTS:
            with self.subTest(family=family):
                label = "A long stored label </script> & friends"
                row = {family + "_id": 1024, name: label, "movie_count": 2, "dated_movie_count": 1,
                       "undated_movie_count": 1, "popularity_known_movie_count": 1,
                       "avg_popularity": Decimal("0.12345678901234567890")}
                self.cursor.fetchall.return_value = [row]
                self.cursor.reset_mock()
                response = self.client.post("/analytics/" + family, data={"limit": "99999"})
                self.assertEqual(response.status_code, 200)
                self.cursor.execute.assert_called_once_with(ASSOCIATION_QUERIES[family], (5,))
                self.assertIn("MAX_EXECUTION_TIME(10000)", ASSOCIATION_QUERIES[family])
                self.connect.return_value.cursor.assert_called_with(dictionary=True, read_timeout=11)
                html = response.get_data(as_text=True)
                payload = re.search(r'id="release-series">(.*?)</script>', html).group(1)
                self.assertEqual(json.loads(payload), {"labels": [label], "counts": [2]})
                for text in ("0.12345678901234567890", "&lt;/script&gt;", "1024", "table-responsive", "chart-fallback"):
                    self.assertIn(text, html)
                self.assertNotIn(label, html)

    def test_empty_timeout_and_database_failure(self):
        for family, *_ in REPORTS:
            path = "/analytics/" + family
            self.cursor.execute.side_effect = None
            self.cursor.fetchall.return_value = []
            empty = self.client.post(path)
            self.assertEqual(empty.status_code, 200)
            self.assertIn(b"labels are available", empty.data)
            self.assertNotIn(b"<canvas", empty.data)
            for error, message in (
                (mysql.connector.Error("private", errno=3024), b"time limit"),
                (mysql.connector.errors.ReadTimeoutError("private"), b"time limit"),
                (mysql.connector.Error("private", errno=1142), b"temporarily unavailable"),
            ):
                self.cursor.execute.side_effect = error
                failed = self.client.post(path)
                self.assertEqual(failed.status_code, 503)
                self.assertIn(message, failed.data)
                self.assertNotIn(b"private", failed.data)
                self.assertNotIn(b"<canvas", failed.data)
