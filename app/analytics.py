"""Bounded industry analytics with separate release and rating populations.

The original full-snapshot views remain unchanged as historical evidence.
Financial NULL, decimal and positive-pair semantics match those views.
"""

import re

from .analytics_policy import RATING_MIN_VOTES, date_window, released_sql
from .db import get_mysql
from .movies import InvalidSearch

YEAR_LIMIT = 20
GENRE_YEAR_SQL = f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) */
       g.genre_id, g.name AS genre_name, YEAR(m.release_date) AS release_year,
       COUNT(*) AS movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= {RATING_MIN_VOTES} THEN m.vote_average END) AS rated_movie_count,
       AVG(CASE WHEN m.vote_count >= {RATING_MIN_VOTES} THEN m.vote_average END) AS avg_rating
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
WHERE g.name = %s AND m.release_date >= %s AND m.release_date < %s
  AND {released_sql()}
GROUP BY g.genre_id, g.name, YEAR(m.release_date)
ORDER BY release_year ASC, g.genre_id ASC
LIMIT %s
"""

# Rank with the narrow status/date and junction indexes, then fetch full
# metrics only for the five selected companies. Eligibility applies in both phases.
COMPANY_SQL = f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) */ c.company_id, c.name AS company_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       MIN(m.release_date) AS first_release_date,
       MAX(m.release_date) AS latest_release_date,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= {RATING_MIN_VOTES} THEN m.vote_average END) AS rated_movie_count,
       AVG(CASE WHEN m.vote_count >= {RATING_MIN_VOTES} THEN m.vote_average END) AS avg_rating
FROM (
    SELECT links.company_id, COUNT(*) AS movie_count
    FROM Movie AS source USE INDEX (idx_movie_status_release)
    JOIN Movie_Company AS links ON links.movie_id = source.movie_id
    WHERE {released_sql('source')}
    GROUP BY links.company_id
    HAVING COUNT(*) >= %s
    ORDER BY movie_count DESC, links.company_id ASC
    LIMIT %s
) AS ranked
JOIN Production_Company AS c ON c.company_id = ranked.company_id
JOIN Movie_Company AS mc ON mc.company_id = ranked.company_id
JOIN Movie AS m ON m.movie_id = mc.movie_id
WHERE {released_sql()}
GROUP BY c.company_id, c.name
ORDER BY movie_count DESC, c.company_id ASC
"""

# Materialize the filtered financial fields once for both aggregates. Only
# positive pairs enter the window sort; coverage retains every qualifying film.
FINANCIAL_SQL = f"""
WITH financial_base AS (
SELECT m.movie_id, YEAR(m.release_date) AS release_year, m.budget, m.revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.budget AS DECIMAL(20,0)) END AS paired_budget,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0)) END AS paired_revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0))
                   - CAST(m.budget AS DECIMAL(20,0)) END AS reported_difference
    FROM Movie AS m
    WHERE {released_sql()} AND m.release_date >= %s AND m.release_date < %s
), annual AS (

SELECT /*+ NO_MERGE(f) */ f.release_year,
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
FROM financial_base AS f
GROUP BY f.release_year
), ranked_pairs AS (
    SELECT /*+ NO_MERGE(f) */ f.release_year,
           CAST(f.reported_difference AS DECIMAL(40,12)) / NULLIF(f.paired_budget, 0) AS roi_ratio,
           ROW_NUMBER() OVER (PARTITION BY f.release_year ORDER BY
               CAST(f.reported_difference AS DECIMAL(40,12)) / NULLIF(f.paired_budget, 0), f.movie_id) AS pair_position,
           COUNT(*) OVER (PARTITION BY f.release_year) AS pair_count
    FROM financial_base AS f
    WHERE f.reported_difference IS NOT NULL
), medians AS (
    SELECT release_year, AVG(roi_ratio) AS median_reported_roi_ratio
    FROM ranked_pairs
    WHERE pair_position IN (FLOOR((pair_count + 1) / 2), FLOOR((pair_count + 2) / 2))
    GROUP BY release_year
)
SELECT /*+ MAX_EXECUTION_TIME(10000) */ annual.*, medians.median_reported_roi_ratio
FROM annual LEFT JOIN medians ON medians.release_year = annual.release_year
ORDER BY annual.release_year ASC
LIMIT %s
"""


def _association_sql(lookup, junction, identity, label):
    # Covering status/date and popularity scans joined by ID avoid wide Movie
    # row reads. A statement-local 16 MiB buffer bounds hash-join memory.
    # USE INDEX permits a hash join; FORCE INDEX caused repeated
    # scans in the measured plan. Add names only after ranking five groups.
    return f"""
SELECT /*+ MAX_EXECUTION_TIME(10000) SET_VAR(join_buffer_size=16777216) */
       d.{identity}, d.name AS {label}, ranked.movie_count,
       ranked.movie_count AS dated_movie_count, 0 AS undated_movie_count,
       ranked.popularity_known_movie_count, ranked.avg_popularity
FROM (
    SELECT /*+ BNL(p) JOIN_ORDER(m,p,j) */ j.{identity}, COUNT(*) AS movie_count,
           COUNT(p.popularity) AS popularity_known_movie_count,
           AVG(p.popularity) AS avg_popularity
    FROM Movie AS m USE INDEX (idx_movie_status_release)
    JOIN Movie AS p USE INDEX (idx_movie_popularity) ON p.movie_id = m.movie_id
    JOIN {junction} AS j ON j.movie_id = m.movie_id
    WHERE {released_sql()}
    GROUP BY j.{identity}
    ORDER BY movie_count DESC, j.{identity} ASC
    LIMIT %s
) AS ranked
JOIN {lookup} AS d ON d.{identity} = ranked.{identity}
ORDER BY ranked.movie_count DESC, d.{identity} ASC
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
    start, end = date_window(*year_bounds(start_text, end_text))
    return _fetch(GENRE_YEAR_SQL, (genre_name, start, end, YEAR_LIMIT))


def company_rows():
    return _fetch(COMPANY_SQL, (1, 5))


def financial_rows(start_text, end_text):
    start, end = date_window(*year_bounds(start_text, end_text))
    return _fetch(FINANCIAL_SQL, (start, end, YEAR_LIMIT))
