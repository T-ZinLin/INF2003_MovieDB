"""Independent median populations and presentation contracts (no live writes)."""

from decimal import Decimal, localcontext
import sqlite3
from statistics import median
import unittest
from unittest.mock import patch

from app import create_app
from app.analytics import FINANCIAL_SQL
from app.presentation import roi_percent


# Budget/revenue pairs; zero and unknown amounts must not enter either ROI.
PAIR_CASES = {
    2010: [(100, 50), (100, 100), (100, 300)],  # odd: negative, zero, positive
    2011: [(100, 50), (100, 100), (100, 200), (100, 400)],  # even
    2012: [(100, 50), (100, 50), (100, 200), (100, 200)],  # tied middle
    2013: [(3, 1)],  # single, recurring decimal and negative
    2014: [(None, 100), (100, None), (0, 500), (100, 0), (None, None)],
    2015: [(1, 100000000), (100, 110), (100, 120)],  # retain tiny-budget outlier
    2016: [(1000000000000, 1000000000001), (1000000000000, 1000000000003)],
    2017: [(None, None)],
}


def reference(pairs):
    with localcontext() as context:
        context.prec = 80
        ratios = [(Decimal(r) - Decimal(b)) / Decimal(b) for b, r in pairs
                  if b is not None and r is not None and b > 0 and r > 0]
        return (median(ratios) if ratios else None,
                sum(ratios) / len(ratios) if ratios else None, len(ratios))


class FinancialROITests(unittest.TestCase):
    def test_window_median_matches_independent_reference_and_preserves_coverage(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.create_function('YEAR', 1, lambda d: int(d[:4]))
        db.execute('CREATE TABLE Movie(movie_id INTEGER PRIMARY KEY, release_date TEXT, status TEXT, budget REAL, revenue REAL)')
        identity = 0
        for year, pairs in PAIR_CASES.items():
            for budget, revenue in pairs:
                identity += 1
                db.execute('INSERT INTO Movie VALUES (?,?,?,?,?)', (identity, f'{year}-01-01', 'Released', budget, revenue))
        # Ineligible records never enter the coverage count or the ordered pairs.
        db.execute("INSERT INTO Movie VALUES (999,'2010-01-01','Planned',1,999999999)")
        query = FINANCIAL_SQL.replace('%s', '?')
        rows = db.execute(query, ('2010-01-01', '2018-01-01', 20)).fetchall()
        for row in rows:
            pairs = PAIR_CASES[row['release_year']]
            med, mean, count = reference(pairs)
            self.assertEqual(row['positive_pair_movie_count'], count)
            self.assertEqual(row['movie_count'], len(pairs))
            for key, expected in [('median_reported_roi_ratio', med), ('avg_reported_roi_ratio', mean)]:
                if expected is None:
                    self.assertIsNone(row[key])
                else:
                    self.assertAlmostEqual(row[key], float(expected), places=8)
            for field, index in [('budget', 0), ('revenue', 1)]:
                known = [pair[index] for pair in pairs if pair[index] is not None]
                self.assertEqual(row[field + '_known_movie_count'], len(known))
                self.assertEqual(row[field + '_missing_movie_count'], len(pairs) - len(known))
                self.assertEqual(row['total_reported_' + field], sum(known) if known else None)
        self.assertEqual(db.execute(query, ('1990-01-01', '1991-01-01', 20)).fetchall(), [])

    def test_exact_percentage_keeps_precision_and_unknown_zero_distinction(self):
        for value in [None, Decimal('0'), Decimal('-0.6666666666666667'),
                      Decimal('0.5384615384615385'), Decimal('99999999'),
                      Decimal('0.000000000000000002')]:
            html = str(roi_percent(value))
            if value is None:
                self.assertEqual(html, 'Not available')
            else:
                self.assertIn(f'data-exact="{value}"', html)
                self.assertIn('Exact ROI:', html)
                self.assertIn('ratio:', html)
                self.assertIn('class="exact-value"', html)
        self.assertIn('53.85%', roi_percent(Decimal('0.5384615384615385')))
        self.assertIn('0.00%', roi_percent(Decimal('0')))
        self.assertIn('-66.67%', roi_percent(Decimal('-0.6666666666666667')))

    def test_median_precedes_retained_mean_and_shared_count_with_accessible_explanation(self):
        row = dict(release_year=2018, movie_count=10, budget_known_movie_count=5,
                   revenue_known_movie_count=4, positive_pair_movie_count=3,
                   total_reported_budget=100, total_reported_revenue=200,
                   median_reported_roi_ratio=Decimal('0.5384615384615385'),
                   avg_reported_roi_ratio=Decimal('195.4129133225723924'))
        with create_app({'TESTING': True}).test_client() as client, patch('app.routes.financial_rows', return_value=[row]):
            html = client.post('/analytics/financial', data={'year_start': '2018', 'year_end_exclusive': '2019'}).get_data(as_text=True)
        self.assertLess(html.index('>Median ROI<'), html.index('>Mean ROI<'))
        for text in ['Shared contributing films', 'two middle values', 'highly sensitive to outliers',
                     'not net profit or investor returns', 'Missing values remain unknown',
                     'aria-describedby="roi-explanation roi-limitations"', '53.85%', '19,541.29%']:
            self.assertIn(text, html)


if __name__ == '__main__':
    unittest.main()
