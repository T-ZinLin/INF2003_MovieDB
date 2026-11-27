"""Industry analytics scope, independent of curated movie discovery."""

from datetime import date, timedelta

FIRST_RELEASE = date(1888, 1, 1)
LAST_RELEASE = date(2026, 11, 24)
RATING_MIN_VOTES = 1_000


def released_sql(alias="m"):
    # Only trusted application constants/internal aliases are interpolated.
    return (f"{alias}.status = 'Released' "
            f"AND {alias}.release_date >= '{FIRST_RELEASE.isoformat()}' "
            f"AND {alias}.release_date <= '{LAST_RELEASE.isoformat()}'")


def date_window(start_year, end_year):
    # An exclusive year of 10000 is accepted by the existing form contract.
    # Clamp the upper bound before constructing a Python date; out-of-scope
    # windows naturally return no rows, without expanding the report scope.
    end = min(date(min(end_year, 9999), 1, 1), LAST_RELEASE + timedelta(days=1))
    return date(start_year, 1, 1), end


TEMPLATE_POLICY = {"analytics_first_release": FIRST_RELEASE,
                   "analytics_last_release": LAST_RELEASE,
                   "analytics_rating_min_votes": RATING_MIN_VOTES}
