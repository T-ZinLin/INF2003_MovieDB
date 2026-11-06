"""Bounded, read-only Stage 2 analytics queries."""

import re

from .db import get_mysql
from .movies import InvalidSearch

YEAR_LIMIT = 20
GENRE_YEAR_SQL = """
SELECT /*+ MAX_EXECUTION_TIME(10000) */
       genre_id, genre_name, release_year, movie_count,
       popularity_known_movie_count, avg_popularity,
       rated_movie_count_min100, avg_rating_min100
FROM v_genre_year_analytics
WHERE genre_name = %s AND release_year >= %s AND release_year < %s
ORDER BY release_year ASC, genre_id ASC
LIMIT %s
"""


COMPANY_SQL = """

SELECT /*+ MAX_EXECUTION_TIME(10000) */ c.company_id, c.name AS company_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       MIN(m.release_date) AS first_release_date,
       MAX(m.release_date) AS latest_release_date,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS rated_movie_count_min100,
       AVG(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS avg_rating_min100
FROM (
    SELECT c0.company_id, COUNT(mc0.movie_id) AS movie_count
    FROM Production_Company AS c0
    LEFT JOIN Movie_Company AS mc0 ON mc0.company_id = c0.company_id
    GROUP BY c0.company_id
    HAVING COUNT(mc0.movie_id) >= %s
    ORDER BY movie_count DESC, c0.company_id ASC
    LIMIT %s
) AS selected
JOIN Production_Company AS c ON c.company_id = selected.company_id
LEFT JOIN Movie_Company AS mc ON mc.company_id = c.company_id
LEFT JOIN Movie AS m ON m.movie_id = mc.movie_id
GROUP BY c.company_id, c.name
ORDER BY movie_count DESC, c.company_id ASC
"""

FINANCIAL_SQL = """

SELECT /*+ MAX_EXECUTION_TIME(10000) */ release_year, movie_count,
       budget_known_movie_count, budget_missing_movie_count,
       revenue_known_movie_count, revenue_missing_movie_count,
       avg_reported_budget, total_reported_budget,
       avg_reported_revenue, total_reported_revenue,
       positive_pair_movie_count,
       paired_total_reported_budget, paired_total_reported_revenue,
       avg_reported_revenue_minus_budget, total_reported_revenue_minus_budget,
       avg_reported_roi_ratio
FROM v_financial_year_analytics
WHERE release_year >= %s AND release_year < %s
ORDER BY release_year ASC
LIMIT %s
"""


def _association_sql(lookup, junction, identity, label):
    # Identifiers come only from the two fixed reports below. Every junction
    # row has a Movie FK, so counting links gives the view's COUNT(m.movie_id).
    return f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) */
       ranked.{identity}, ranked.name AS {label}, ranked.movie_count,
       ranked.movie_count - COUNT(undated.movie_id) AS dated_movie_count,
       COUNT(undated.movie_id) AS undated_movie_count,
       COUNT(p.popularity) AS popularity_known_movie_count,
       AVG(p.popularity) AS avg_popularity
FROM (
    SELECT d.{identity}, d.name, COUNT(j.movie_id) AS movie_count
    FROM {lookup} AS d
    LEFT JOIN {junction} AS j ON j.{identity} = d.{identity}
    GROUP BY d.{identity}, d.name
    ORDER BY movie_count DESC, d.{identity} ASC
    LIMIT %s
) AS ranked
LEFT JOIN {junction} AS links ON links.{identity} = ranked.{identity}
LEFT JOIN Movie AS p FORCE INDEX (idx_movie_popularity) ON p.movie_id = links.movie_id
LEFT JOIN Movie AS undated FORCE INDEX (idx_movie_release_date)
       ON undated.release_date IS NULL AND undated.movie_id = links.movie_id
GROUP BY ranked.{identity}, ranked.name, ranked.movie_count
ORDER BY ranked.movie_count DESC, ranked.{identity} ASC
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
