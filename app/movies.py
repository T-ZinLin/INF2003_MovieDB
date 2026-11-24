"""Read-only MySQL movie queries, adapted from the Stage 2 SQL examples."""

from .db import get_mysql
from .catalogue import eligible_sql

MAX_PREFIX_LENGTH = 500  # Movie.title is VARCHAR(500).
RESULT_LIMIT = 20

# Preserve Stage 2 projection, collation and ordering. The deadline only bounds
# execution; no LOWER(), COLLATE override, CLI wrappers or user-supplied SQL.
TITLE_PREFIX_QUERY = f"""
SELECT /*+ MAX_EXECUTION_TIME(2000) */
       m.movie_id, m.title, m.release_date,
       m.vote_average, m.vote_count, m.popularity, m.poster_path
FROM Movie AS m
WHERE m.title LIKE %s ESCAPE '='
  AND {eligible_sql()}
ORDER BY m.title ASC, m.movie_id ASC
LIMIT %s
"""


class InvalidSearch(ValueError):
    """A user-facing validation message without the submitted input."""


def search_movies(prefix):
    """Return at most 20 literal-prefix matches; blank input never connects.

    Preserve nonblank text exactly, including leading/trailing spaces and
    backslashes. '=' is the explicit LIKE escape character, escaped first.
    """
    if len(prefix) > MAX_PREFIX_LENGTH:
        raise InvalidSearch(f"Enter a title prefix of {MAX_PREFIX_LENGTH} characters or fewer.")
    if not prefix.strip():
        return []
    pattern = prefix.replace("=", "==").replace("%", "=%").replace("_", "=_") + "%"
    with get_mysql().cursor(dictionary=True) as cursor:
        cursor.execute(TITLE_PREFIX_QUERY, (pattern, RESULT_LIMIT))
        return cursor.fetchall()
