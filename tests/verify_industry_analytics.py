"""Opt-in, bounded read-only live analytics verification; no database writes."""

import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flask import template_rendered
from app import create_app
from app.analytics import ASSOCIATION_QUERIES, COMPANY_SQL, FINANCIAL_SQL, GENRE_YEAR_SQL
from app.analytics_policy import released_sql
from app.db import get_mysql


def verify(output):
    output.mkdir(parents=True, exist_ok=True)
    app = create_app()
    evidence = {"policy": {"status": "Released", "first_date": "1888-01-01",
                "last_date": "2026-11-24", "base_vote_minimum": None,
                "rating_vote_minimum": 1000, "adult_exclusion": False}, "reports": {}, "plans": {}}
    with app.app_context():
        cn = get_mysql()
        cn.start_transaction(readonly=True)
        with cn.cursor(dictionary=True, read_timeout=11) as cursor:
            cursor.execute(f"""SELECT /*+ MAX_EXECUTION_TIME(10000) */ COUNT(*) AS movies
                FROM Movie AS m USE INDEX (idx_movie_status_release) WHERE {released_sql()}""")
            evidence['analytical_population'] = cursor.fetchone()['movies']
            plans = {'genre': (GENRE_YEAR_SQL, ('Action', date(2019,1,1), date(2020,1,1), 20)),
                     'financial': (FINANCIAL_SQL, (date(2018,1,1), date(2021,1,1), 20)),
                     'company': (COMPANY_SQL, (1,5)),
                     **{key: (sql,(5,)) for key,sql in ASSOCIATION_QUERIES.items()}}
            for name,(sql,params) in plans.items():
                cursor.execute('EXPLAIN FORMAT=TREE ' + sql, params)
                evidence['plans'][name] = next(iter(cursor.fetchone().values()))
                cursor.execute('SHOW WARNINGS')
                assert not cursor.fetchall(), name + ' has optimizer warnings'

        http = app.test_client()
        captured = []
        def capture(sender, template, context, **extra):
            captured.append(context)
        cases = [('genre','/analytics',{'genre':'Action','year_start':'2019','year_end_exclusive':'2020'}),
                 ('financial','/analytics/financial',{'year_start':'2018','year_end_exclusive':'2021'}),
                 *[(family,'/analytics/'+family,{}) for family in ('company','country','language')],
                 ('genre-default','/analytics',{'genre':'Action','year_start':'2010','year_end_exclusive':'2021'})]
        with template_rendered.connected_to(capture, app):
            for name,path,data in cases:
                captured.clear()
                start = perf_counter()
                response = http.post(path, data=data)
                elapsed = round(perf_counter()-start,3)
                assert response.status_code == 200, (name,response.status_code)
                context = captured[-1]
                rows, chart = context['rows'], context['chart']
                assert rows, name
                html = response.get_data(as_text=True)
                payload = json.loads(re.search(r'id="release-series">(.*?)</script>',html).group(1))
                assert payload == chart
                if name == 'financial':
                    assert chart['budgetTotals'] == [str(r['total_reported_budget']) if r['total_reported_budget'] is not None else None for r in rows]
                    assert chart['revenueTotals'] == [str(r['total_reported_revenue']) if r['total_reported_revenue'] is not None else None for r in rows]
                else:
                    assert chart['counts'] == [r['movie_count'] for r in rows]
                for row in rows:
                    if 'rated_movie_count' in row:
                        assert row['rated_movie_count'] <= row['movie_count']
                    if 'undated_movie_count' in row:
                        assert row['undated_movie_count'] == 0
                assert 'No vote minimum for release counts' in html
                (output/(name+'.html')).write_text(html,encoding='utf-8')
                evidence['reports'][name] = {'seconds':elapsed,'rows':rows,'chart':chart}
                print(name, elapsed, 'seconds;', len(rows), 'rows', flush=True)
        cn.rollback()
    (output/'verification.json').write_text(json.dumps(evidence,default=str,indent=2),encoding='utf-8')
    print('Analytical population:',evidence['analytical_population'])
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    verify(parser.parse_args().output_dir)
