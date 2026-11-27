"""Ranking eligibility, SQL contract, Flask rendering and failure handling."""

from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import sqlite3
import unittest
from unittest.mock import patch

import mysql.connector

from app import create_app
from app.rankings import HIGHEST_REVENUE, TOP_RATED


class RankingQueryTests(unittest.TestCase):
    def setUp(self):
        # Disposable in-memory fixtures exercise ties, thresholds and SQL NULLs
        # that may never occur in the first 20 live results.
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("""CREATE TABLE Movie(movie_id INTEGER, title TEXT,
            release_date TEXT, vote_average NUMERIC, vote_count INTEGER,
            popularity NUMERIC, budget INTEGER, revenue INTEGER, poster_path TEXT)""")
        self.db.executemany("""INSERT INTO Movie(movie_id, vote_average, vote_count, revenue)
                               VALUES (?, ?, ?, ?)""", [
            (4, 9, 10000, 10), (1, 9, 10000, 10), (2, 9, 10001, 1),
            (3, 10, 9999, 0), (5, 0, 10000, None), (6, None, 10001, -1),
            (7, 10, None, 9007199254740993), (8, -1, 10001, 9007199254740992),
        ])
        self.db.execute("UPDATE Movie SET release_date='2010-01-01'")

    def test_top_rated_threshold_nulls_and_all_three_ordering_keys(self):
        rows = self.db.execute(TOP_RATED.replace("%s", "?"), (0, 10000, 20))
        self.assertEqual([row[0] for row in rows], [2, 1, 4, 5])

    def test_revenue_threshold_nulls_and_descending_id_ties(self):
        rows = self.db.execute(HIGHEST_REVENUE.replace("%s", "?"), (20,))
        self.assertEqual([row[0] for row in rows], [8, 4, 1, 2])

    def test_both_queries_cap_results_with_more_than_twenty_eligible(self):
        self.db.executemany("INSERT INTO Movie(movie_id,vote_average,vote_count,revenue,release_date) VALUES (?,8,10000,1,'2010-01-01')",
                            [(i,) for i in range(20, 50)])
        for query, params in ((TOP_RATED, (0, 10000, 20)), (HIGHEST_REVENUE, (20,))):
            self.assertEqual(len(self.db.execute(query.replace("%s", "?"), params).fetchall()), 20)

    def test_selects_match_stage_two_sources(self):
        folder = Path(__file__).resolve().parents[1] / "sql/queries"
        for name, query in (("top_rated_movies", TOP_RATED), ("highest_revenue_movies", HIGHEST_REVENUE)):
            script = (folder / (name + ".sql")).read_text()
            source = script.split(f"PREPARE {name} FROM '")[1].split("';")[0]
            self.assertEqual(" ".join(source.replace("''", "'").replace("?", "%s").split()), " ".join(query.split()))


class RankingPageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "MYSQL_USER": "test", "MYSQL_PASSWORD": "test"})
        self.client = self.app.test_client()
        self.connect = self.enterContext(patch("app.db.mysql.connector.connect"))
        self.cursor = self.connect.return_value.cursor.return_value.__enter__.return_value
        self.row = dict(movie_id=9007199254740993, title="<Example>", release_date=date(1960, 2, 29),
                        vote_average=Decimal("9.010"), vote_count=12345, revenue=9007199254740993)
        self.cursor.fetchall.return_value = [self.row]

    def test_default_ranking_exact_rating_votes_and_safe_link(self):
        response = self.client.get("/rankings?minimum_vote_count=0&limit=100000")
        self.assertEqual(response.status_code, 200)
        self.cursor.execute.assert_called_once_with(TOP_RATED, (Decimal("0.000"), 10000, 20))
        for token in (b"9.010", b"12,345", b"1960-02-29", b"&lt;Example&gt;", b'<span class="visually-hidden">Rank </span>1</span>', b'title="9.010">9.0</span>',
                      b"/movies/9007199254740993?ranking=top-rated"):
            self.assertIn(token, response.data)
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_revenue_is_exact_and_missing_date_is_explicit(self):
        self.row["release_date"] = None
        response = self.client.get("/rankings?ranking=highest-revenue&limit=999")
        self.assertEqual(response.status_code, 200)
        self.cursor.execute.assert_called_once_with(HIGHEST_REVENUE, (20,))
        for token in (b"9,007,199,254,740,993", b"Release date unavailable",
                      b"/movies/9007199254740993?ranking=highest-revenue"):
            self.assertIn(token, response.data)
        self.assertIn(b"US$9,007,199,254,740,993", response.data)

    def test_invalid_ranking_and_write_rejected_before_connecting(self):
        response = self.client.get("/rankings", query_string={"ranking": "' OR 1=1 --"})
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose Top Rated or Highest Revenue", response.data)
        self.assertNotIn(b"1=1", response.data)
        self.assertEqual(self.client.post("/rankings").status_code, 405)
        self.connect.assert_not_called()

    def test_empty_rankings_distinct_from_failure(self):
        self.cursor.fetchall.return_value = []
        for ranking in ("top-rated", "highest-revenue"):
            response = self.client.get("/rankings", query_string={"ranking": ranking})
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"No movies meet", response.data)

    def test_profile_back_link_for_both_lists_and_missing_profile(self):
        with patch("app.routes.get_movie_profile") as lookup:
            for ranking, label in (("top-rated", "Top Rated"), ("highest-revenue", "Highest Revenue")):
                for doc, status in (({"_id": 15, "title": "Example"}, 200), (None, 404)):
                    lookup.return_value = doc
                    response = self.client.get("/movies/15", query_string={"ranking": ranking})
                    self.assertEqual(response.status_code, status)
                    self.assertIn(f'href="/rankings?ranking={ranking}"'.encode(), response.data)
                    self.assertIn(f"Back to {label}".encode(), response.data)
            self.connect.assert_not_called()

    def test_configuration_connection_and_query_errors_redacted(self):
        self.app.config["MYSQL_PASSWORD"] = ""
        response = self.client.get("/rankings")
        self.assertEqual(response.status_code, 503)
        self.connect.assert_not_called()
        self.app.config["MYSQL_PASSWORD"] = "test"
        for mock in (self.connect, self.cursor.execute):
            mock.side_effect = mysql.connector.Error("private-sentinel")
            response = self.client.get("/rankings?ranking=highest-revenue")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(b"private-sentinel", response.data)
            self.assertIn(b"Connection status", response.data)
            mock.side_effect = None
        self.connect.return_value.close.assert_called_once()
        self.connect.return_value.commit.assert_not_called()
