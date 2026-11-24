"""Stage 2 ranking SELECTs with Connector/Python placeholders."""

from decimal import Decimal

from .db import get_mysql
from .catalogue import TOP_RATED_MIN_VOTES, eligible_sql
from .movies import InvalidSearch, RESULT_LIMIT

TOP_RATED = f"""
SELECT m.movie_id, m.title, m.release_date,
       m.vote_average, m.vote_count, m.popularity, m.poster_path
FROM Movie AS m
WHERE m.vote_average >= %s
  AND m.vote_count >= %s
  AND {eligible_sql()}
ORDER BY m.vote_average DESC, m.vote_count DESC, m.movie_id ASC
LIMIT %s
"""

HIGHEST_REVENUE = f"""
SELECT m.movie_id, m.title, m.release_date,
       m.budget, m.revenue, m.vote_average, m.poster_path
FROM Movie AS m
WHERE m.revenue > 0
  AND {eligible_sql()}
ORDER BY m.revenue DESC, m.movie_id DESC
LIMIT %s
"""

RANKING_LABELS = {"top-rated": "Top Rated", "highest-revenue": "Highest Revenue"}


def ranked_movies(ranking):
    if ranking == "top-rated":
        query, params = TOP_RATED, (Decimal("0.000"), TOP_RATED_MIN_VOTES, RESULT_LIMIT)
    elif ranking == "highest-revenue":
        query, params = HIGHEST_REVENUE, (RESULT_LIMIT,)
    else:
        raise InvalidSearch("Choose Top Rated or Highest Revenue.")
    with get_mysql().cursor(dictionary=True) as cursor:
        cursor.execute(query, params)
        return cursor.fetchall()
