"""Independent fixtures for broader analytics and unchanged discovery scope."""

from collections import Counter
from datetime import date
from decimal import Decimal
import unittest

from app import create_app
from app.analytics import ASSOCIATION_QUERIES, COMPANY_SQL, FINANCIAL_SQL, GENRE_YEAR_SQL
from app.analytics_policy import date_window
from app.presentation import financial_summary, usd
import test_catalogue_policy as catalogue_fixtures


class IndustryAnalyticsTests(unittest.TestCase):
    setUp = catalogue_fixtures.CataloguePolicyTests.setUp
    rows = catalogue_fixtures.CataloguePolicyTests.rows

    def add_movie(self, identity, released, status='Released', votes=1000, rating=8,
                  popularity=0, budget=None, revenue=None):
        self.db.execute("""INSERT INTO Movie(movie_id,title,release_date,status,vote_count,
            vote_average,popularity,budget,revenue,adult) VALUES (?,?,?,?,?,?,?,?,?,1)""",
            (identity, 'Fixture', released, status, votes, rating, popularity, budget, revenue))
        self.db.execute('INSERT INTO Movie_Genre VALUES (?,1)', (identity,))
        for family in ('Company', 'Country', 'Language'):
            self.db.execute(f'INSERT INTO Movie_{family} VALUES (?,1)', (identity,))

    def reference_movies(self):
        # Independent Python selection, not the application's SQL-policy helper.
        return [dict(row) for row in self.db.execute('SELECT * FROM Movie')
                if row['status'] == 'Released' and row['release_date'] is not None
                and date(1888, 1, 1) <= date.fromisoformat(row['release_date']) <= date(2026, 11, 24)]

    def test_status_date_boundaries_and_adult_records(self):
        for identity, released, status in (
            (9, '1887-12-31', 'Released'), (10, '1888-01-01', 'Released'),
            (11, '2020-01-01', 'Canceled'), (12, '2020-01-01', 'Planned'),
            (13, '2020-01-01', None), (14, '2026-11-24', 'Released'),
            (15, '2026-11-25', 'Released'), (16, None, 'Released'),
        ):
            self.add_movie(identity, released, status)
        rows = self.rows(GENRE_YEAR_SQL, ('Action', '1880-01-01', '2031-01-01', 200))
        expected = Counter(int(m['release_date'][:4]) for m in self.reference_movies())
        self.assertEqual({r['release_year']: r['movie_count'] for r in rows}, dict(expected))
        self.assertEqual(expected[1888], 1)
        self.assertEqual(expected[2026], 2)

    def test_rating_denominator_is_independent_of_release_and_popularity_counts(self):
        self.add_movie(9, '2020-01-01', votes=999, rating=10, popularity=None)
        self.add_movie(10, '2020-01-01', votes=1000, rating=0, popularity=0)
        self.add_movie(11, '2020-01-01', votes=1000, rating=None, popularity=4)
        row = self.rows(GENRE_YEAR_SQL, ('Action', '2020-01-01', '2021-01-01', 20))[0]
        movies = [m for m in self.reference_movies() if m['release_date'].startswith('2020')]
        ratings = [m['vote_average'] for m in movies if (m['vote_count'] or 0) >= 1000 and m['vote_average'] is not None]
        popularity = [m['popularity'] for m in movies if m['popularity'] is not None]
        self.assertEqual(row['movie_count'], len(movies))
        self.assertEqual(row['rated_movie_count'], len(ratings))
        self.assertAlmostEqual(row['avg_rating'], sum(ratings) / len(ratings))
        self.assertEqual(row['popularity_known_movie_count'], len(popularity))
        self.assertAlmostEqual(row['avg_popularity'], sum(popularity) / len(popularity))

    def test_association_rankings_match_independent_counts_and_allow_multiple_labels(self):
        for family in ('Company', 'Country', 'Language'):
            self.db.execute(f'INSERT INTO Movie_{family} VALUES (6,2)')
        eligible = {m['movie_id'] for m in self.reference_movies()}
        queries = [('Company', COMPANY_SQL, (1, 5)),
                   ('Country', ASSOCIATION_QUERIES['country'], (5,)),
                   ('Language', ASSOCIATION_QUERIES['language'], (5,))]
        for family, query, params in queries:
            key = family.lower() + '_id'
            counts = Counter(row[key] for row in self.db.execute(f'SELECT * FROM Movie_{family}')
                             if row['movie_id'] in eligible)
            expected = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
            self.assertEqual([(r[key], r['movie_count']) for r in self.rows(query, params)], expected)
            self.assertGreater(sum(counts.values()), len(eligible))

    def test_finances_include_low_vote_films_and_preserve_independent_populations(self):
        self.add_movie(9, '2020-01-01', votes=0, budget=None, revenue=7)
        self.add_movie(10, '2020-01-01', votes=None, budget=20, revenue=None)
        movies = [m for m in self.reference_movies() if m['release_date'].startswith('2020')]
        row = self.rows(FINANCIAL_SQL, ('2020-01-01', '2021-01-01', 20))[0]
        budgets = [m['budget'] for m in movies if m['budget'] is not None]
        revenues = [m['revenue'] for m in movies if m['revenue'] is not None]
        pairs = [(Decimal(str(m['budget'])), Decimal(str(m['revenue']))) for m in movies
                 if (m['budget'] or 0) > 0 and (m['revenue'] or 0) > 0]
        self.assertEqual(row['movie_count'], len(movies))
        self.assertEqual(row['budget_known_movie_count'], len(budgets))
        self.assertEqual(row['revenue_known_movie_count'], len(revenues))
        self.assertEqual(row['total_reported_budget'], sum(budgets))
        self.assertEqual(row['total_reported_revenue'], sum(revenues))
        self.assertEqual(row['positive_pair_movie_count'], len(pairs))
        self.assertAlmostEqual(row['avg_reported_roi_ratio'], float(sum((r-b)/b for b,r in pairs)/len(pairs)))
        self.add_movie(11, '1900-01-01', votes=0, rating=None, popularity=None)
        empty = self.rows(FINANCIAL_SQL, ('1900-01-01', '1901-01-01', 20))[0]
        self.assertEqual(empty['movie_count'], 1)
        self.assertEqual(empty['positive_pair_movie_count'], 0)
        self.assertIsNone(empty['total_reported_revenue'])
        self.assertIsNone(empty['avg_reported_roi_ratio'])

    def test_year_10000_and_scope_notes(self):
        self.assertEqual(date_window(9999, 10000), (date(9999, 1, 1), date(2026, 11, 25)))
        client = create_app({'TESTING': True}).test_client()
        for path in ('/analytics/reports', '/analytics/company', '/analytics/financial', '/analytics/country', '/analytics/language'):
            html = client.get(path).get_data(as_text=True)
            self.assertIn('No vote minimum for release counts', html)
            self.assertIn('1 Jan 1888', html)
            self.assertNotIn('Movie discovery: 1,000+', html)
        self.assertIn('Movie discovery: 1,000+', client.get('/movies').get_data(as_text=True))

    def test_selected_period_summary_matches_independent_film_totals(self):
        self.add_movie(9, '2019-01-01', votes=0, budget=150, revenue=None)
        self.add_movie(10, '2020-01-01', votes=None, budget=None, revenue=7)
        self.add_movie(11, '2019-01-01', votes=0, budget=0, revenue=0)
        self.add_movie(12, '1900-01-01', votes=0, budget=None, revenue=None)
        rows = self.rows(FINANCIAL_SQL, ('2019-01-01', '2021-01-01', 20))
        summary = financial_summary(rows)
        films = [m for m in self.reference_movies() if 2019 <= int(m['release_date'][:4]) < 2021]
        self.assertEqual(summary['movie_count'], len(films))
        for field in ('budget', 'revenue'):
            values = [Decimal(str(m[field])) for m in films if m[field] is not None]
            self.assertEqual(summary[field], sum(values))
            self.assertEqual(summary[field + '_count'], len(values))
        unknown = financial_summary(self.rows(FINANCIAL_SQL, ('1900-01-01', '1901-01-01', 20)))
        self.assertIsNone(unknown['budget'])
        self.assertIsNone(unknown['revenue'])
        self.assertEqual(unknown['movie_count'], 1)
        self.assertIsNone(financial_summary([])['revenue'])

    def test_summary_and_full_usd_keep_large_exact_values_and_unknowns(self):
        large = Decimal('900719925474099312345678901234567890.01')
        row = dict(total_reported_budget=large, total_reported_revenue=None,
                   budget_known_movie_count=1, revenue_known_movie_count=0, movie_count=1)
        summary = financial_summary([row, row])
        self.assertEqual(summary['budget'], Decimal('1801439850948198624691357802469135780.02'))
        self.assertIn('US$900,719,925,474,099,312,345,678,901,234,567,890', usd(large))
        self.assertIn(str(large), usd(large))
        self.assertEqual(usd(None), 'Not available')
        self.assertIn('US$0', usd(0))
