"""Opt-in, read-only checks against the configured local catalogue databases.

Run from the repository root: python tests/verify_catalogue_policy.py --output-dir PATH
Writes only HTML/JSON evidence files. Does not start servers or modify databases.
"""

import argparse
import json
from pathlib import Path
import re
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.analytics import ASSOCIATION_QUERIES, COMPANY_SQL, FINANCIAL_SQL, GENRE_YEAR_SQL
from app.catalogue import CANDIDATE_CTE, RELEASE_CUTOFF, eligible_sql
from app.db import get_mongodb, get_mysql
from app.filters import GENRE_DATE_QUERY
from app.movies import TITLE_PREFIX_QUERY
from app.rankings import HIGHEST_REVENUE, TOP_RATED


def verify(output):
    output.mkdir(parents=True, exist_ok=True)
    evidence = {"cutoff": RELEASE_CUTOFF.isoformat(), "minimum_votes": 1000,
                "top_rated_minimum_votes": 10000, "pages": [], "plans": {}}
    app = create_app()
    with app.app_context():
        connection = get_mysql()
        connection.start_transaction(readonly=True)
        with connection.cursor(dictionary=True, read_timeout=11) as cursor:
            cursor.execute(CANDIDATE_CTE + f"""
                SELECT /*+ MAX_EXECUTION_TIME(10000) */ COUNT(*) AS catalogue_movies,
                       SUM(m.vote_count >= 10000 AND m.vote_average >= 0) AS top_rated_movies
                FROM catalogue_candidates AS eligible
                JOIN Movie AS m ON m.movie_id = eligible.movie_id WHERE {eligible_sql()}
            """)
            evidence["counts"] = {key: int(value) for key, value in cursor.fetchone().items()}
            cursor.execute("SELECT genre_id FROM Genre WHERE name = %s", ("Action",))
            action_id = cursor.fetchone()["genre_id"]
            # Confirm rejected IDs actually exist in both stores, rather than
            # passing a 404 test because a document is missing altogether.
            excluded = []
            for reason, condition in (
                ("low_votes", "title LIKE 'Inception%' AND vote_count < 1000"),
                ("future_release", "release_date > '2026-11-24'"),
                ("unknown_release", "release_date IS NULL"),
            ):
                cursor.execute("SELECT /*+ MAX_EXECUTION_TIME(2000) */ movie_id FROM Movie WHERE "
                               + condition + " LIMIT 1")
                row = cursor.fetchone()
                assert row, reason
                identity = row["movie_id"]
                assert get_mongodb().movies.find_one({"_id": identity}, {"_id": 1}, max_time_ms=2000)
                excluded.append((reason, identity))

            plans = {
                "search": (TITLE_PREFIX_QUERY, ("Inception%", 20)),
                "filter": (GENRE_DATE_QUERY + " ORDER BY m.release_date DESC, m.movie_id DESC LIMIT %s", (action_id, 20)),
                "top-rated": (TOP_RATED, (0, 10000, 20)),
                "revenue": (HIGHEST_REVENUE, (20,)),
                "genre": (GENRE_YEAR_SQL, ("Action", 2019, 2020, 20)),
                "company": (COMPANY_SQL, (1, 5)),
                "financial": (FINANCIAL_SQL, (2018, 2021, 20)),
                "country": (ASSOCIATION_QUERIES["country"], (5,)),
                "language": (ASSOCIATION_QUERIES["language"], (5,)),
            }
            for name, (query, params) in plans.items():
                cursor.execute("EXPLAIN FORMAT=TREE " + query, params)
                evidence["plans"][name] = next(iter(cursor.fetchone().values()))

        http = app.test_client()
        cases = [
            ("home", "/", None, 200),
            ("search", "/movies?q=Inception", None, 200),
            ("filter", f"/movies/filter?genre_id={action_id}&release_start=2019-01-01&release_end=2020-01-01", None, 200),
            ("top-rated", "/rankings", None, 200),
            ("revenue", "/rankings?ranking=highest-revenue", None, 200),
            ("profile", "/movies/27205", None, 200),
            ("directory", "/analytics/reports", None, 200),
            ("genre", "/analytics", {"genre": "Action", "year_start": "2019", "year_end_exclusive": "2020"}, 200),
            ("financial", "/analytics/financial", {"year_start": "2018", "year_end_exclusive": "2021"}, 200),
            *[(family, "/analytics/" + family, {}, 200) for family in ("company", "country", "language")],
            *[(reason, f"/movies/{identity}", None, 404) for reason, identity in excluded],
        ]
        for name, path, data, status in cases:
            start = perf_counter()
            response = http.get(path) if data is None else http.post(path, data=data)
            elapsed = round(perf_counter() - start, 3)
            assert response.status_code == status, (name, response.status_code)
            html = response.get_data(as_text=True)
            assert "1,000+ votes" in html and "24 Nov 2026" in html
            if name == "search":
                assert re.findall(r'data-movie-id="(\d+)"', html) == ["27205"]
            if name == "top-rated":
                assert "Minimum 10,000 votes" in html
                assert re.findall(r'data-movie-id="(\d+)"', html)[0] == "238"
            (output / (name + ".html")).write_text(html, encoding="utf-8")
            evidence["pages"].append({"name": name, "path": path, "status": status, "seconds": elapsed})
            print(name, status, elapsed, flush=True)
        connection.rollback()
    (output / "verification.json").write_text(json.dumps(evidence, indent=2, default=str), encoding="utf-8")
    print("Counts:", evidence["counts"])
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    verify(parser.parse_args().output_dir)
