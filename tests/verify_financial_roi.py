"""Opt-in read-only MySQL median verification, with the production 10-second guard."""

import argparse
from datetime import date
from decimal import Decimal, localcontext
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app
from app.analytics import FINANCIAL_SQL
from app.analytics_policy import date_window
from app.db import get_mysql
from test_financial_roi import PAIR_CASES, reference


def fixture_check(cursor):
    cases = {**PAIR_CASES, 2018: [(18446744073709551615, 1), (1, 18446744073709551615)]}
    # Decimal strings avoid JSON's signed-integer coercion at BIGINT UNSIGNED's
    # upper boundary; JSON_TABLE explicitly creates exact DECIMAL source fields.
    films = [dict(movie_id=i + 1, release_date=f'{year}-01-01', status='Released',
                  budget=str(b) if b is not None else None, revenue=str(r) if r is not None else None)
             for i, (year, b, r) in enumerate((year, b, r) for year, pairs in cases.items() for b, r in pairs)]
    films += [dict(movie_id=999, release_date='2010-01-01', status='Planned', budget=1, revenue=999999),
              dict(movie_id=1000, release_date=None, status='Released', budget=1, revenue=999999)]
    # JSON_TABLE supplies a read-only virtual Movie source. No temporary schema,
    # tables, inserts or changes to imported records are needed.
    virtual = """FROM JSON_TABLE(%s, '$[*]' COLUMNS (
        movie_id INT PATH '$.movie_id', release_date DATE PATH '$.release_date',
        status VARCHAR(20) PATH '$.status', budget DECIMAL(20,0) PATH '$.budget',
        revenue DECIMAL(20,0) PATH '$.revenue')) AS m"""
    query = FINANCIAL_SQL.replace('FROM Movie AS m', virtual)
    cursor.execute(query, (json.dumps(films), date(2010, 1, 1), date(2019, 1, 1), 20))
    rows = cursor.fetchall()
    assert len(rows) == len(cases)
    with localcontext() as context:
        context.prec = 80
        for row in rows:
            pairs = cases[row['release_year']]
            med, mean, count = reference(pairs)
            assert row['positive_pair_movie_count'] == count, (row['release_year'], row['positive_pair_movie_count'], count, row)
            assert row['movie_count'] == len(pairs)
            for key, expected in [('median_reported_roi_ratio', med), ('avg_reported_roi_ratio', mean)]:
                if expected is None:
                    assert row[key] is None
                else:
                    assert isinstance(row[key], Decimal)
                    assert abs(row[key] - expected) < Decimal('1e-16'), (row['release_year'], key, row[key], expected)
            for field, index in [('budget', 0), ('revenue', 1)]:
                known = [Decimal(pair[index]) for pair in pairs if pair[index] is not None]
                assert row[field + '_known_movie_count'] == len(known)
                assert row[field + '_missing_movie_count'] == len(pairs) - len(known)
                assert row['total_reported_' + field] == (sum(known) if known else None)
            positive = [(Decimal(b), Decimal(r)) for b, r in pairs if b is not None and r is not None and b > 0 and r > 0]
            for key, values in [('paired_total_reported_budget', [b for b, r in positive]),
                                ('paired_total_reported_revenue', [r for b, r in positive]),
                                ('total_reported_revenue_minus_budget', [r-b for b, r in positive])]:
                assert row[key] == (sum(values) if values else None)
    cursor.execute(query, (json.dumps(films), date(1990, 1, 1), date(1991, 1, 1), 20))
    assert cursor.fetchall() == []
    return rows


def verify(output, fixtures_only=False):
    evidence = {'production_limit_ms': 10000, 'cursor_timeout_seconds': 11, 'ranges': []}
    with create_app().app_context():
        connection = get_mysql()
        connection.start_transaction(readonly=True)
        with connection.cursor(dictionary=True, read_timeout=11) as cursor:
            evidence['mysql_fixture_rows'] = fixture_check(cursor)
            print('MySQL Decimal median fixtures and all previous financial aggregates passed.', flush=True)
            if not fixtures_only:
                old = json.loads((ROOT / 'docs/financial_display_verification.json').read_text())['financial']['rows']
                investigation = json.loads((ROOT / 'docs/financial_roi_investigation.json').read_text())['years']
                for start, end in [(2018, 2019), (2018, 2021), (2011, 2021), (2007, 2027)]:
                    params = (*date_window(start, end), 20)
                    cursor.execute('EXPLAIN FORMAT=TREE ' + FINANCIAL_SQL, params)
                    plan = next(iter(cursor.fetchone().values()))
                    before = perf_counter()
                    cursor.execute(FINANCIAL_SQL, params)
                    rows = cursor.fetchall()
                    seconds = round(perf_counter() - before, 3)
                    assert seconds < 10, 'No performance headroom: do not raise safeguards'
                    if (start, end) == (2018, 2021):
                        assert len(rows) == len(old)
                        for row, baseline in zip(json.loads(json.dumps(rows, default=str)), old):
                            assert all(row[key] == value for key, value in baseline.items())
                            expected = Decimal(investigation[str(row['release_year'])]['median_roi_percent'])
                            assert abs(Decimal(row['median_reported_roi_ratio']) * 100 - expected) < Decimal('1e-12')
                    evidence['ranges'].append(dict(start=start, end_exclusive=end, seconds=seconds, plan=plan, rows=rows))
                    print(start, end, seconds, 'seconds', flush=True)
        connection.rollback()
    output.write_text(json.dumps(evidence, default=str, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--fixtures-only', action='store_true')
    args = parser.parse_args()
    verify(args.output, args.fixtures_only)
