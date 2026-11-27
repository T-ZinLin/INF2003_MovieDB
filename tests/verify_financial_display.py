"""Opt-in read-only financial/profile display check; writes HTML/JSON evidence."""

import argparse
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from flask import render_template, template_rendered
from app import create_app
from app.presentation import financial_summary


def verify(output):
    output.mkdir(parents=True, exist_ok=True)
    app = create_app()
    captured = []
    def capture(sender, template, context, **extra):
        captured.append(context)
    evidence = {}
    with app.test_client() as client, template_rendered.connected_to(capture, app):
        for name, path, form in (
            ('financial', '/analytics/financial', {'year_start': '2018', 'year_end_exclusive': '2021'}),
            ('profile', '/movies/27205', None),
            ('revenue', '/rankings?ranking=highest-revenue', None),
        ):
            captured.clear()
            start = perf_counter()
            response = client.post(path, data=form) if form else client.get(path)
            seconds = round(perf_counter() - start, 3)
            assert response.status_code == 200, (name, response.status_code)
            (output / (name + '.html')).write_text(response.get_data(as_text=True), encoding='utf-8')
            evidence[name] = {'seconds': seconds}
            if name == 'financial':
                context = captured[-1]
                for key in ('rows', 'chart', 'financial_summary'):
                    evidence[name][key] = context[key]
                baseline = json.loads((Path(__file__).resolve().parents[1] / 'docs/analytics_policy_verification.json').read_text())
                # The approved median is additive; all previous amounts/counts agree.
                actual = json.loads(json.dumps(context['rows'], default=str))
                old = baseline['reports']['financial']['rows']
                assert len(actual) == len(old)
                assert all(all(row[key] == value for key, value in previous.items()) for row, previous in zip(actual, old))
                fixture_context = deepcopy({k: v for k, v in context.items()
                                            if k not in ('request', 'session', 'g')})
            print(name, seconds, 'seconds', flush=True)
    # Explicit synthetic display cases, without changing or querying any database.
    for name, amount in [('unknown', None), ('zero', 0), ('large', Decimal('9007199254740993'))]:
        context = deepcopy(fixture_context)
        row = context['rows'][0]
        context['rows'] = [row]
        for field in ('budget', 'revenue'):
            row['total_reported_' + field] = amount
            row[field + '_known_movie_count'] = 0 if amount is None else 1
            row[field + '_missing_movie_count'] = row['movie_count'] - row[field + '_known_movie_count']
        context['chart'] = {'years': [row['release_year']],
                            'budgetTotals': [str(amount) if amount is not None else None],
                            'revenueTotals': [str(amount) if amount is not None else None]}
        context['financial_summary'] = financial_summary(context['rows'])
        with app.test_request_context('/analytics/financial', method='POST'):
            html = render_template('analytics_comparisons.html', **context)
        (output / (name + '.html')).write_text(html, encoding='utf-8')
    (output / 'verification.json').write_text(json.dumps(evidence, default=str, indent=2), encoding='utf-8')
    print('Annual results unchanged; summary:', evidence['financial']['financial_summary'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    verify(parser.parse_args().output_dir)
