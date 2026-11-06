"""Private repository. Callers supply a fresh, dedicated connection per operation."""

from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from secrets import randbits
import re

from mysql.connector import Error, IntegrityError


ID_BASE = 1 << 62
INT64_MAX = (1 << 63) - 1
FIELDS = ("title", "release_date", "budget", "vote_average")
READ_SQL = """
    SELECT movie_id, title, release_date, budget, vote_average, revision
    FROM Demo_Movie WHERE movie_id = %s
"""


class DemoConflict(Exception):
    """A duplicate identity, stale revision or database constraint prevented the edit."""


class StaleRevision(DemoConflict):
    """The submitted revision is no longer current."""


class NotOwned(LookupError):
    """There is no active, marked demonstration movie for this ID."""


class CommitUnconfirmed(Exception):
    """Read this ID and its registry state before deciding whether to retry."""

    def __init__(self, movie_id):
        self.movie_id = movie_id
        super().__init__(f"Commit outcome unknown for movie {movie_id}.")


def _fields(values, *, creating):
    if not isinstance(values, dict) or not values or values.keys() - set(FIELDS):
        raise ValueError("Provide only editable movie fields.")
    if creating and "title" not in values:
        raise ValueError("Title is required.")
    fields = values.copy()
    if "title" in fields:
        title = fields["title"]
        if not isinstance(title, str) or not title.strip() or len(title) > 500:
            raise ValueError("Title must contain text and fit 500 characters.")
        title.encode("utf-8")  # Reject unpaired Unicode surrogates before SQL.
    released = fields.get("release_date")
    if released is not None:
        if isinstance(released, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", released):
            released = date.fromisoformat(released)
        if type(released) is not date or released.year < 1000:
            raise ValueError("Use a MySQL calendar date or None.")
        fields["release_date"] = released
    budget = fields.get("budget")
    if budget is not None and (type(budget) is not int or not 1 <= budget <= INT64_MAX):
        raise ValueError("Budget must be a positive Int64 amount or None.")
    rating = fields.get("vote_average")
    if rating is not None:
        if isinstance(rating, str) and re.fullmatch(r"[0-9]{1,2}(?:\.[0-9]{1,3})?", rating):
            rating = Decimal(rating)
        elif type(rating) is int and 0 <= rating <= 10:
            rating = Decimal(rating)
        if (not isinstance(rating, Decimal) or not rating.is_finite() or
                not 0 <= rating <= 10 or rating.as_tuple().exponent < -3):
            raise ValueError("Rating must be exact, between 0 and 10, with at most three decimal places.")
        fields["vote_average"] = rating.quantize(Decimal("0.001"))
    return fields


def _identity(movie_id):
    if type(movie_id) is not int or not 1 <= movie_id <= INT64_MAX:
        raise ValueError("Movie ID must be a positive Int64.")


@contextmanager
def _transaction(connect, movie_id, *, readonly=False):
    with connect() as connection:
        connection.start_transaction(readonly=readonly)
        try:
            with connection.cursor(dictionary=True) as cursor:
                yield cursor
        except Error as exc:
            connection.rollback()
            if exc.errno == 31001:
                raise NotOwned("Only active demonstration movies can be edited.") from None
            if exc.errno == 31002:
                raise StaleRevision("This movie changed. Read the current revision before editing.") from None
            if exc.errno == 1062:
                raise DemoConflict("Movie ID already exists or has been retired.") from None
            if isinstance(exc, IntegrityError) or exc.errno in (1451, 1452, 3819, 1369):
                raise DemoConflict("A database constraint prevented this operation.") from None
            raise
        except BaseException:
            connection.rollback()
            raise
        try:
            connection.commit()
        except Error:
            # Connection close discards a still-open transaction. COMMIT may
            # already have reached MySQL. Never retry a write automatically.
            if readonly:
                raise
            raise CommitUnconfirmed(movie_id) from None


class DemoMovies:
    def __init__(self, connect):
        self.connect = connect

    @staticmethod
    def allocate_id():
        return ID_BASE + randbits(62)

    def create(self, values, *, reserved_id=None):
        fields = _fields(values, creating=True)
        movie_id = self.allocate_id() if reserved_id is None else reserved_id
        _identity(movie_id)
        if movie_id < ID_BASE:
            raise ValueError("Invalid demo reservation.")
        self._write("create", movie_id, None, fields)
        return movie_id

    def read(self, movie_id):
        _identity(movie_id)
        with _transaction(self.connect, movie_id, readonly=True) as cursor:
            cursor.execute(READ_SQL, (movie_id,))
            return cursor.fetchone()

    def update(self, movie_id, expected_revision, values):
        self._write("update", movie_id, expected_revision, _fields(values, creating=False))
        return expected_revision + 1

    def delete(self, movie_id, expected_revision):
        self._write("delete", movie_id, expected_revision, {})
        return expected_revision + 1

    def _write(self, action, movie_id, expected_revision, fields):
        _identity(movie_id)
        if action != "create" and (type(expected_revision) is not int or not 1 <= expected_revision <= INT64_MAX):
            raise ValueError("Provide the positive integer revision from the last read.")
        with _transaction(self.connect, movie_id) as cursor:
            cursor.execute("CALL demo_movie_write(%s,%s,%s,%s,%s,%s,%s,%s)",
                           (action, movie_id, expected_revision, ",".join(fields),
                            *(fields.get(key) for key in FIELDS)))
