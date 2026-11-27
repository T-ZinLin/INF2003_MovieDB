"""Eligibility boundaries and aggregation populations, without live writes."""

from datetime import datetime, timezone
import re
import sqlite3
import unittest

from app.analytics import ASSOCIATION_QUERIES, COMPANY_SQL, FINANCIAL_SQL, GENRE_YEAR_SQL
from app.catalogue import eligible_mongo
from app.filters import GENRE_DATE_QUERY
from app.movies import TITLE_PREFIX_QUERY
from app.rankings import HIGHEST_REVENUE, TOP_RATED


class CataloguePolicyTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.create_function("YEAR", 1, lambda value: int(value[:4]) if value else None)
        self.db.executescript("""
            CREATE TABLE Movie(movie_id INTEGER PRIMARY KEY, title TEXT, release_date TEXT,
                vote_average NUMERIC, vote_count INTEGER, popularity NUMERIC, budget REAL,
                revenue REAL, poster_path TEXT, adult INTEGER, status TEXT DEFAULT 'Released');
            CREATE TABLE Genre(genre_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE Movie_Genre(movie_id INTEGER, genre_id INTEGER);
            CREATE TABLE Production_Company(company_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE Movie_Company(movie_id INTEGER, company_id INTEGER);
            CREATE TABLE Country(country_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE Movie_Country(movie_id INTEGER, country_id INTEGER);
            CREATE TABLE Language(language_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE Movie_Language(movie_id INTEGER, language_id INTEGER);
            INSERT INTO Genre VALUES(1,'Action');
            INSERT INTO Production_Company VALUES(1,'Eligible'),(2,'Excluded');
            INSERT INTO Country VALUES(1,'Eligible'),(2,'Excluded');
            INSERT INTO Language VALUES(1,'Eligible'),(2,'Excluded');
        """)
        # Excluded films have extreme ratings/finances and dominate label 2.
        # They must not affect aggregates or take up the first LIMIT slots.
        films = [
            (1, '2020-01-01', 999), (2, '2020-01-01', None),
            (3, None, 20000), (4, '2030-01-01', 20000),
            (5, '2026-11-25', 20000), (6, '2026-11-24', 1000),
            (7, '2020-01-01', 9999), (8, '2020-01-01', 10000),
        ]
        for identity, released, votes in films:
            eligible = identity >= 6
            self.db.execute("INSERT INTO Movie(movie_id,title,release_date,vote_average,vote_count,popularity,budget,revenue,poster_path,adult) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (identity, f"Film {identity}", released, 8 if eligible else 10,
                             votes, 2 if eligible else 999, 100, 200 if eligible else 999999,
                             None, 1 if identity == 6 else 0))
            self.db.execute("INSERT INTO Movie_Genre VALUES (?,1)", (identity,))
            for family in ("Company", "Country", "Language"):
                self.db.execute(f"INSERT INTO Movie_{family} VALUES (?,?)",
                                (identity, 1 if eligible else 2))

    def rows(self, query, params):
        query = query.replace(" USE INDEX (idx_movie_status_release)", "").replace(" USE INDEX (idx_movie_popularity)", "").replace("%s", "?")
        return self.db.execute(query, params).fetchall()

    def test_search_and_filter_apply_policy_before_limit(self):
        self.assertEqual([r['movie_id'] for r in self.rows(TITLE_PREFIX_QUERY, ('Film%', 2))], [6, 7])
        query = GENRE_DATE_QUERY + ' ORDER BY m.release_date DESC, m.movie_id DESC LIMIT %s'
        self.assertEqual([r['movie_id'] for r in self.rows(query, (1, 20))], [6, 8, 7])

    def test_rankings_use_distinct_vote_thresholds(self):
        self.assertEqual([r['movie_id'] for r in self.rows(TOP_RATED, (0, 10000, 20))], [8])
        self.assertEqual([r['movie_id'] for r in self.rows(HIGHEST_REVENUE, (20,))], [8, 7, 6])

    def test_genre_and_finances_aggregate_only_eligible_movies(self):
        genre = self.rows(GENRE_YEAR_SQL, ('Action', '2020-01-01', '2027-01-01', 20))
        self.assertEqual([(r['release_year'], r['movie_count'], r['avg_rating']) for r in genre],
                         [(2020, 4, 8), (2026, 1, 8)])
        finance = self.rows(FINANCIAL_SQL, ('2020-01-01','2031-01-01',20))
        self.assertEqual([(r['release_year'], r['movie_count'], r['total_reported_revenue']) for r in finance],
                         [(2020, 4, 2000398), (2026, 1, 200)])

    def test_top_labels_rank_after_filtering(self):
        company = self.rows(COMPANY_SQL, (1, 1))[0]
        self.assertEqual((company['company_id'], company['movie_count'], company['avg_rating']), (1, 3, 8))
        for family in ('country', 'language'):
            result = self.rows(ASSOCIATION_QUERIES[family], (1,))[0]
            self.assertEqual((result[family + '_id'], result['movie_count'], result['avg_popularity']), (1, 3, 2))
            self.assertEqual(result['undated_movie_count'], 0)

    def test_mongo_policy_includes_cutoff_day_and_excludes_unknown_dates(self):
        predicate = eligible_mongo()
        self.assertEqual(predicate['ratings.vote_count'], {'$gte': 1000})
        self.assertEqual(predicate['release_date'], {
            '$type': 'date', '$lt': datetime(2026, 11, 25, tzinfo=timezone.utc)})
        self.assertNotIn('adult', predicate)
