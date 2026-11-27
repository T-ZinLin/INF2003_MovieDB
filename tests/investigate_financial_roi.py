"""Opt-in bounded read-only investigation; never changes application statistics."""

import argparse
from datetime import date
from decimal import Decimal, localcontext
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app
from app.db import get_mysql

QUERY = """SELECT /*+ MAX_EXECUTION_TIME(10000) */ movie_id, title, release_date,
                  budget, revenue
           FROM Movie USE INDEX (idx_movie_status_release)
           WHERE status = 'Released' AND release_date >= %s AND release_date < %s
             AND budget > 0 AND revenue > 0
           ORDER BY movie_id LIMIT 2001"""


def investigate(output):
    app = create_app()
    evidence = {'scope': 'Positive budget/revenue pairs, Released, release years 2018–2020',
                'query': QUERY, 'years': {}, 'countries': []}
    baseline = json.loads((ROOT / 'docs/financial_display_verification.json').read_text())
    with app.app_context(), localcontext() as decimal_context:
        decimal_context.prec = 60
        connection = get_mysql()
        connection.start_transaction(readonly=True)
        with connection.cursor(dictionary=True, read_timeout=11) as cursor:
            cursor.execute('SELECT /*+ MAX_EXECUTION_TIME(10000) */ country_id, name FROM Country WHERE country_id IN (238,111,77,84,236) ORDER BY country_id')
            evidence['countries'] = cursor.fetchall()
            for year in (2018, 2019, 2020):
                params = (date(year, 1, 1), date(year + 1, 1, 1))
                cursor.execute('EXPLAIN FORMAT=TREE ' + QUERY, params)
                plan = next(iter(cursor.fetchone().values()))
                start = perf_counter()
                cursor.execute(QUERY, params)
                rows = cursor.fetchall()
                seconds = round(perf_counter() - start, 3)
                assert len(rows) < 2001, 'Bound reached; cannot claim complete population'
                expected = next(r for r in baseline['financial']['rows'] if r['release_year'] == year)
                assert len(rows) == expected['positive_pair_movie_count'], 'Pair population changed; investigate before comparing'
                for row in rows:
                    row['roi_ratio'] = (Decimal(row['revenue']) - Decimal(row['budget'])) / Decimal(row['budget'])
                    row['roi_percent'] = row['roi_ratio'] * 100
                rows.sort(key=lambda row: (-row['roi_ratio'], row['movie_id']))
                ratios = [row['roi_ratio'] for row in rows]
                mean = sum(ratios) / len(ratios)
                assert abs(mean - Decimal(expected['avg_reported_roi_ratio'])) < Decimal('0.000000000001')
                total_budget = sum(Decimal(row['budget']) for row in rows)
                total_revenue = sum(Decimal(row['revenue']) for row in rows)
                sensitivity = {}
                for count in (1, 5, 10):
                    remaining = ratios[count:]
                    sensitivity[str(count)] = {'mean_percent_without_top': sum(remaining) / len(remaining) * 100,
                                              'share_of_ratio_sum_percent': sum(ratios[:count]) / sum(ratios) * 100}
                small_budgets = {}
                for threshold in (10, 100, 1000, 10000, 100000):
                    selected = [row for row in rows if row['budget'] <= threshold]
                    small_budgets[str(threshold)] = {'count': len(selected),
                        'share_of_ratio_sum_percent': sum(row['roi_ratio'] for row in selected) / sum(ratios) * 100}
                summary = {'seconds': seconds, 'plan': plan, 'paired_movies': len(rows),
                    'mean_roi_percent': mean * 100, 'median_roi_percent': median(ratios) * 100,
                    'aggregate_difference_budget_ratio_percent': (total_revenue - total_budget) / total_budget * 100,
                    'negative_roi_movies': sum(r < 0 for r in ratios),
                    'zero_roi_movies': sum(r == 0 for r in ratios),
                    'small_reported_budgets': small_budgets, 'sensitivity': sensitivity,
                    'top_outliers': rows[:10], 'all_pairs': rows}
                evidence['years'][str(year)] = summary
                print(year, 'pairs', len(rows), 'seconds', seconds, 'mean %', round(mean*100, 4),
                      'median %', round(median(ratios)*100, 4), flush=True)
            identities = sorted({r['movie_id'] for s in evidence['years'].values() for r in s['top_outliers'][:5]})
            cursor.execute('SELECT /*+ MAX_EXECUTION_TIME(10000) */ movie_id, title, runtime, vote_count, original_language '
                           'FROM Movie WHERE movie_id IN (' + ','.join(['%s'] * len(identities)) + ') LIMIT 20', identities)
            evidence['outlier_context'] = cursor.fetchall()
        connection.rollback()
    output.write_text(json.dumps(evidence, default=str, indent=2), encoding='utf-8')
    print('Evidence:', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    investigate(parser.parse_args().output)
