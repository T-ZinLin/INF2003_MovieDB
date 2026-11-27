"""Genre/year dashboard tests use the application contract and synthetic rows."""

from decimal import Decimal
from datetime import date
from app.analytics_policy import date_window
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import mysql.connector

from app import create_app
from app.analytics import GENRE_YEAR_SQL
from app.filters import GENRES_QUERY


class GenreYearTests(unittest.TestCase):
    def setUp(self):
        app = create_app({"TESTING": True, "MYSQL_USER": "test", "MYSQL_PASSWORD": "test"})
        self.client = app.test_client()
        self.connect = self.enterContext(patch("app.db.mysql.connector.connect"))
        self.cursor = self.connect.return_value.cursor.return_value.__enter__.return_value
        self.genres = [{"genre_id": 1, "name": "Action"}, {"genre_id": 2, "name": "action"}]

    def submit(self, genre="Action", start="2010", end="2021"):
        return self.client.post("/analytics", data={"genre": genre, "year_start": start,
                                                   "year_end_exclusive": end})

    def test_opening_page_even_with_parameters_only_loads_genres(self):
        self.cursor.fetchall.return_value = self.genres
        response = self.client.get("/analytics?genre=Action&year_start=2010&year_end_exclusive=2021")
        self.assertEqual(response.status_code, 200)
        self.cursor.execute.assert_called_once_with(GENRES_QUERY)
        for value in (b'value="Action" selected', b'value="action"', b'Run analysis'):
            self.assertIn(value, response.data)
        self.assertNotIn(b'<canvas', response.data)

    def test_sql_matches_stage_two_projection_predicates_and_order(self):
        path = Path(__file__).resolve().parents[1] / "sql/queries/genre_trends.sql"
        reference = path.read_text().split("PREPARE genre_trends FROM '")[1].split("';")[0]
        actual = GENRE_YEAR_SQL
        self.assertEqual(" ".join(actual.split()), " ".join(reference.replace("''", "'").replace("?", "%s").split()))

    def test_invalid_inputs_never_execute_view_query(self):
        self.cursor.fetchall.return_value = self.genres
        for genre, start, end in (("ACTION","2010","2021"), ("' OR 1=1 --","2010","2021"),
                                  ("Action","","2021"), ("Action","0999","1010"),
                                  ("Action","2020","2010"), ("Action","2010","2010"),
                                  ("Action","2010","2031"), ("Action","9999","10001"),
                                  ("Action","２０１０","2021"), ("Action","2010","2021.5")):
            with self.subTest(genre=genre, start=start, end=end):
                self.cursor.reset_mock()
                self.assertEqual(self.submit(genre,start,end).status_code, 400)
                self.cursor.execute.assert_called_once_with(GENRES_QUERY)

    def test_full_window_and_year_domain_edges(self):
        for start,end in (("1000","1020"), ("9999","10000")):
            self.cursor.fetchall.side_effect = [self.genres, []]
            response = self.submit("action",start,end)
            self.assertEqual(response.status_code, 200)
            self.cursor.execute.assert_called_with(GENRE_YEAR_SQL, ("action",*date_window(int(start),int(end)),20))
            self.connect.return_value.cursor.assert_called_with(dictionary=True, read_timeout=11)
            self.assertIn(b"No dated releases", response.data)
            self.assertNotIn(b'<canvas', response.data)

    def test_chart_and_table_preserve_actual_groups_counts_nulls_and_precision(self):
        hostile = "</script><script>alert(1)</script>"
        base = dict(genre_id=3, genre_name=hostile, movie_count=3, popularity_known_movie_count=2,
                    avg_popularity=Decimal("0.12345678901234567890"), rated_movie_count=0,
                    avg_rating=None)
        self.cursor.fetchall.side_effect = [[{"genre_id":3,"name":hostile}],
                                           [dict(base, release_year=2010),
                                            dict(base, release_year=2012, movie_count=2,
                                                 avg_rating=Decimal("0.0000000"), rated_movie_count=1)]]
        response = self.submit(hostile)
        self.cursor.execute.assert_called_with(GENRE_YEAR_SQL,(hostile,date(2010,1,1),date(2021,1,1),20))
        html = response.get_data(as_text=True)
        payload = re.search(r'<script type="application/json" id="release-series">(.*?)</script>', html)
        self.assertEqual(json.loads(payload.group(1)), {"years":[2010,2012],"counts":[3,2]})
        for token in ("0.12345678901234567890","Not available","0.0000000","&lt;/script&gt;","table below"):
            self.assertIn(token,html)
        self.assertNotIn(hostile,html)
        self.assertLess(html.index("<th scope=\"row\">2010"), html.index("<th scope=\"row\">2012"))

    def test_failed_or_timed_out_query_has_no_partial_chart(self):
        for error, notice in ((mysql.connector.Error("private", errno=1142), b"temporarily unavailable"),
                              (mysql.connector.Error("private", errno=3024), b"time limit"),
                              (mysql.connector.errors.ReadTimeoutError("private"), b"time limit")):
            self.cursor.fetchall.side_effect = [self.genres]
            self.cursor.execute.side_effect = [None,error]
            response = self.submit()
            self.assertEqual(response.status_code, 503)
            self.assertIn(notice,response.data)
            self.assertNotIn(b'private',response.data)
            self.assertNotIn(b'<canvas',response.data)

    def test_genre_lookup_failure_and_empty_lookup(self):
        self.connect.side_effect = mysql.connector.Error("private")
        self.assertEqual(self.client.get("/analytics").status_code,503)
        self.connect.side_effect = None
        self.cursor.fetchall.return_value = []
        self.assertIn(b"No genre choices".lower(), self.client.get("/analytics").data.lower())
