"""Bounded analytics over eligible movies, before aggregation or ranking.

The original full-snapshot views remain unchanged as historical evidence.
Financial NULL, decimal and positive-pair semantics match those views.
"""

import re

from .catalogue import CANDIDATE_CTE, eligible_sql
from .db import get_mysql
from .movies import InvalidSearch

YEAR_LIMIT = 20
GENRE_YEAR_SQL = CANDIDATE_CTE + f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) JOIN_ORDER(eligible, m, mg, g) */
       g.genre_id, g.name AS genre_name, YEAR(m.release_date) AS release_year,
       COUNT(*) AS movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(m.vote_average) AS rated_movie_count,
       AVG(m.vote_average) AS avg_rating
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
JOIN catalogue_candidates AS eligible ON eligible.movie_id = m.movie_id
WHERE g.name = %s AND YEAR(m.release_date) >= %s AND YEAR(m.release_date) < %s
  AND {eligible_sql()}
GROUP BY g.genre_id, g.name, YEAR(m.release_date)
ORDER BY release_year ASC, g.genre_id ASC
LIMIT %s
"""

COMPANY_SQL = CANDIDATE_CTE + f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) JOIN_ORDER(eligible, m, mc, c) */ c.company_id, c.name AS company_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       MIN(m.release_date) AS first_release_date,
       MAX(m.release_date) AS latest_release_date,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(m.vote_average) AS rated_movie_count,
       AVG(m.vote_average) AS avg_rating
FROM catalogue_candidates AS eligible
JOIN Movie AS m ON m.movie_id = eligible.movie_id
JOIN Movie_Company AS mc ON mc.movie_id = m.movie_id
JOIN Production_Company AS c ON c.company_id = mc.company_id
WHERE {eligible_sql()}
GROUP BY c.company_id, c.name
HAVING COUNT(m.movie_id) >= %s
ORDER BY movie_count DESC, c.company_id ASC
LIMIT %s
"""

FINANCIAL_SQL = CANDIDATE_CTE + f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) */ f.release_year,
       COUNT(*) AS movie_count,
       COUNT(f.budget) AS budget_known_movie_count,
       COUNT(*) - COUNT(f.budget) AS budget_missing_movie_count,
       COUNT(f.revenue) AS revenue_known_movie_count,
       COUNT(*) - COUNT(f.revenue) AS revenue_missing_movie_count,
       AVG(f.budget) AS avg_reported_budget,
       SUM(f.budget) AS total_reported_budget,
       AVG(f.revenue) AS avg_reported_revenue,
       SUM(f.revenue) AS total_reported_revenue,
       COUNT(f.reported_difference) AS positive_pair_movie_count,
       SUM(f.paired_budget) AS paired_total_reported_budget,
       SUM(f.paired_revenue) AS paired_total_reported_revenue,
       AVG(f.reported_difference) AS avg_reported_revenue_minus_budget,
       SUM(f.reported_difference) AS total_reported_revenue_minus_budget,
       AVG(CAST(f.reported_difference AS DECIMAL(40,12))
           / NULLIF(f.paired_budget, 0)) AS avg_reported_roi_ratio
FROM (
    SELECT YEAR(m.release_date) AS release_year, m.budget, m.revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.budget AS DECIMAL(20,0)) END AS paired_budget,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0)) END AS paired_revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0))
                   - CAST(m.budget AS DECIMAL(20,0)) END AS reported_difference
    FROM catalogue_candidates AS eligible
    JOIN Movie AS m ON m.movie_id = eligible.movie_id
    WHERE {eligible_sql()} AND YEAR(m.release_date) >= %s AND YEAR(m.release_date) < %s
) AS f
GROUP BY f.release_year
ORDER BY f.release_year ASC
LIMIT %s
"""


def _association_sql(lookup, junction, identity, label):
    # Identifiers are fixed internally. Rank using only eligible associations;
    # excluded movies must not influence which five labels are selected.
    return CANDIDATE_CTE + f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) JOIN_ORDER(eligible, m, j, d) */
       d.{identity}, d.name AS {label}, COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity
FROM catalogue_candidates AS eligible
JOIN Movie AS m ON m.movie_id = eligible.movie_id
JOIN {junction} AS j ON j.movie_id = m.movie_id
JOIN {lookup} AS d ON d.{identity} = j.{identity}
WHERE {eligible_sql()}
GROUP BY d.{identity}, d.name
ORDER BY movie_count DESC, d.{identity} ASC
LIMIT %s
"""


ASSOCIATION_QUERIES = {
    "country": _association_sql("Country", "Movie_Country", "country_id", "country_name"),
    "language": _association_sql("Language", "Movie_Language", "language_id", "spoken_language_name"),
}


def association_rows(family):
    return _fetch(ASSOCIATION_QUERIES[family], (5,))


def year_bounds(start_text, end_text):
    if not re.fullmatch(r"[1-9][0-9]{3}", start_text):
        raise InvalidSearch("Enter a start year between 1000 and 9999.")
    # 10000 is a valid exclusive boundary so year 9999 can be included.
    if not re.fullmatch(r"(?:[1-9][0-9]{3}|10000)", end_text):
        raise InvalidSearch("Enter an exclusive end year between 1001 and 10000.")
    start, end = int(start_text), int(end_text)
    if not 1 <= end - start <= YEAR_LIMIT:
        raise InvalidSearch(f"Choose a range of 1 to {YEAR_LIMIT} years. The end year is excluded.")

    return start, end


def _fetch(query, params):
    with get_mysql().cursor(dictionary=True, read_timeout=11) as cursor:
        cursor.execute(query, params)
        return cursor.fetchall()


def genre_year_rows(genre_name, start_text, end_text, genres):
    if not any(genre["name"] == genre_name for genre in genres):
        raise InvalidSearch("Choose a genre from the list.")
    start, end = year_bounds(start_text, end_text)
    return _fetch(GENRE_YEAR_SQL, (genre_name, start, end, YEAR_LIMIT))


def company_rows():
    return _fetch(COMPANY_SQL, (1, 5))


def financial_rows(start_text, end_text):
    start, end = year_bounds(start_text, end_text)
    return _fetch(FINANCIAL_SQL, (start, end, YEAR_LIMIT))
