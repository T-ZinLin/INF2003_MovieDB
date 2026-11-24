"""Genre/date discovery adapted from Stage 2; all database access is read-only."""

from datetime import date
import re

from .db import get_mysql
from .catalogue import eligible_sql
from .movies import InvalidSearch, RESULT_LIMIT

GENRES_QUERY = """
SELECT /*+ MAX_EXECUTION_TIME(2000) */ genre_id, name
FROM Genre ORDER BY name ASC, genre_id ASC
"""
GENRE_DATE_QUERY = f"""
SELECT /*+ MAX_EXECUTION_TIME(5000) */
       m.movie_id, m.title, g.name AS genre, m.release_date,
       m.vote_average, m.popularity, m.vote_count, m.poster_path
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
WHERE g.genre_id = %s
  AND {eligible_sql()}
"""


def validate_filters(genre_id, release_start="", release_end=""):
    """Blank genre is idle only without dates. End is exclusive, as in Stage 2."""
    if not genre_id:
        if release_start or release_end:
            raise InvalidSearch("Choose a genre before filtering by release date.")
        return None, None, None
    if not re.fullmatch(r"[1-9][0-9]{0,9}", genre_id) or int(genre_id) > 2**32 - 1:
        raise InvalidSearch("Choose a valid genre from the list.")
    dates = []
    for raw in (release_start, release_end):
        if not raw:
            dates.append(None)
            continue
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
                raise ValueError
            value = date.fromisoformat(raw)
            if value.year < 1000:
                raise ValueError
        except ValueError:
            raise InvalidSearch("Enter valid dates from 1000-01-01 to 9999-12-31, or leave them blank.") from None
        dates.append(value)
    start, end = dates
    if start is not None and end is not None and start >= end:
        raise InvalidSearch("The start date must be earlier than the exclusive end date.")
    return int(genre_id), start, end


def list_genres():
    with get_mysql().cursor(dictionary=True) as cursor:
        cursor.execute(GENRES_QUERY)
        return cursor.fetchall()


def filter_movies(genre_id, release_start="", release_end=""):
    identity, start, end = validate_filters(genre_id, release_start, release_end)
    if identity is None:
        return []
    query = GENRE_DATE_QUERY
    params = [identity]
    # Only fixed SQL fragments are assembled; user values are always bound.
    if start is not None:
        query += " AND m.release_date >= %s\n"
        params.append(start)
    if end is not None:
        query += " AND m.release_date < %s\n"
        params.append(end)
    query += " ORDER BY m.release_date DESC, m.movie_id DESC LIMIT %s"
    params.append(RESULT_LIMIT)
    # Stage 2 measured this join above three seconds. Give only this cursor a
    # longer read deadline, allowing the bounded server query to finish first.
    with get_mysql().cursor(dictionary=True, read_timeout=6) as cursor:
        cursor.execute(query, tuple(params))
        return cursor.fetchall()
