"""Render chart regression fixtures from verified SQL evidence, without DB I/O."""

import argparse
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import sys
from unittest.mock import patch
from flask import render_template_string, template_rendered

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app


def render(output):
    output.mkdir(parents=True, exist_ok=True)
    evidence = json.loads((ROOT / 'docs/analytics_policy_verification.json').read_text())
    financial = json.loads((ROOT / 'docs/financial_roi_option_c_verification.json').read_text())
    def native(rows):
        # Numeric exact strings in the evidence came from MySQL Decimal values.
        return [{k: Decimal(v) if isinstance(v, str) and k.startswith(('avg_', 'total_', 'paired_', 'median_')) else v
                 for k, v in row.items()} for row in rows]
    reports = {key: native(value['rows']) for key, value in evidence['reports'].items()}
    reports['financial'] = native(financial['financial']['rows'])
    cases = {}
    def add(name, family, rows, source='verified SQL evidence'):
        cases[name] = {'family': family, 'rows': deepcopy(rows), 'source': source}
    add('genre-single', 'genre', reports['genre'])
    add('genre-multi', 'genre', reports['genre-default'])
    add('genre-short', 'genre', reports['genre-default'][:2])
    add('financial', 'financial', reports['financial'])
    add('financial-single', 'financial', reports['financial'][1:2])
    add('financial-short', 'financial', reports['financial'][:2])
    for family in ('language', 'country', 'company'):
        add(family, family, reports[family])
    rows = deepcopy(reports['country'])
    for i, row in enumerate(rows):
        row['country_id'] = 9999 + i
    rows[0]['country_name'] = 'An unsupported historical country with a long name'
    add('country-unsupported', 'country', rows, 'synthetic unsupported-ID/long-label fixture')
    for family in ('genre', 'financial', 'language'):
        add(family + '-empty', family, [], 'empty-result fixture')
    add('genre-gap', 'genre', reports['genre-default'][:1] + reports['genre-default'][2:3], 'omitted-year fixture')
    add('financial-gap', 'financial', reports['financial'][:1] + reports['financial'][2:3], 'omitted-year fixture')
    for name in ('financial-missing', 'financial-unknown', 'financial-zero', 'financial-large', 'financial-large-safe'):
        rows = deepcopy(reports['financial'])
        if name != 'financial-missing':
            rows = rows[:1]
        for i, row in enumerate(rows):
            if name == 'financial-missing' and i == 0:
                continue
            fields = ('budget', 'revenue') if name != 'financial-missing' else (('budget',) if i == 1 else ('revenue',))
            amount = {'financial-zero': 0, 'financial-large': Decimal('9007199254740993'),
                      'financial-large-safe': Decimal('9007199254740991')}.get(name)
            for field in fields:
                row['total_reported_' + field] = amount
                row['avg_reported_' + field] = amount
                row[field + '_known_movie_count'] = 0 if amount is None else 1
                row[field + '_missing_movie_count'] = row['movie_count'] - row[field + '_known_movie_count']
            row['positive_pair_movie_count'] = 0
            for key in ('paired_total_reported_budget', 'paired_total_reported_revenue',
                        'avg_reported_revenue_minus_budget', 'total_reported_revenue_minus_budget', 'avg_reported_roi_ratio', 'median_reported_roi_ratio'):
                row[key] = None
            if name in ('financial-large', 'financial-large-safe'):
                row.update(positive_pair_movie_count=1, paired_total_reported_budget=amount,
                           paired_total_reported_revenue=amount, avg_reported_revenue_minus_budget=0,
                           total_reported_revenue_minus_budget=0, avg_reported_roi_ratio=0, median_reported_roi_ratio=0)
        add(name, 'financial', rows, 'synthetic missing/zero/large-value fixture')
    rows = deepcopy(reports['language'])
    rows[0]['spoken_language_name'] = 'A very long synthetic spoken-language label for responsive testing'
    rows[-1]['movie_count'] = 0
    rows[-1]['dated_movie_count'] = 0
    rows[-1]['popularity_known_movie_count'] = 0
    rows[-1]['avg_popularity'] = None
    add('language-long', 'language', rows, 'synthetic long-label/zero fixture')
    rows = deepcopy(reports['genre-default'])
    for i in range(9):
        row = deepcopy(rows[-1]); row['release_year'] += 1; rows.append(row)
    for i, row in enumerate(rows):
        row['release_year'] = 2000 + i
    add('genre-twenty', 'genre', rows, 'synthetic maximum-window fixture')
    app = create_app({'TESTING': True})
    captured = []
    def capture(sender, template, context, **extra):
        captured.append(context)
    template_rendered.connect(capture, app)
    with app.test_client() as client, patch('app.db.mysql.connector.connect', side_effect=AssertionError('No live DB calls')):
        for name, case in cases.items():
            family, rows = case['family'], case['rows']
            path = '/analytics' if family == 'genre' else '/analytics/' + family
            years = [r['release_year'] for r in rows] if family in ('genre', 'financial') else []
            form = {'genre': 'Action', 'year_start': str(min(years) if years else 2018),
                    'year_end_exclusive': str(max(years) + 1 if years else 2021)}
            with patch('app.routes.list_genres', return_value=[{'genre_id': 28, 'name': 'Action'}]), \
                 patch('app.routes.genre_year_rows', return_value=rows), \
                 patch('app.routes.financial_rows', return_value=rows), \
                 patch('app.routes.company_rows', return_value=rows), \
                 patch('app.routes.association_rows', return_value=rows):
                response = client.post(path, data=form)
            assert response.status_code == 200, name
            (output / (name + '.html')).write_text(response.get_data(as_text=True), encoding='utf-8')
            if family == 'financial':
                with app.test_request_context(path):
                    before = render_template_string((ROOT / 'tests/fixtures/financial_before_median.html').read_text(encoding='utf-8'), **captured[-1])
                (output / (name + '-before-roi.html')).write_text(before, encoding='utf-8')
    template_rendered.disconnect(capture, app)
    (output / 'cases.json').write_text(json.dumps(cases, default=str, indent=2), encoding='utf-8')
    print('Rendered', len(cases), 'chart fixtures without database I/O:', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    render(parser.parse_args().output_dir)
