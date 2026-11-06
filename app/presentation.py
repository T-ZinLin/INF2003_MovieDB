"""Exact, HTML-escaped-by-Jinja presentation of native MongoDB values."""

from datetime import timezone
from decimal import Decimal

from bson import Decimal128
from jinja2 import Undefined


def profile_value(value):
    if isinstance(value, Undefined):
        return "Not provided"
    if value is None:
        return "Not available"
    if isinstance(value, Decimal128):
        value = value.to_decimal()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, int) and not isinstance(value, bool):
        return format(value, ",d")
    return str(value)


def utc_date(value):
    if value is None or isinstance(value, Undefined):
        return profile_value(value)
    # The existing PyMongo client returns naive datetimes representing UTC.
    # Also support aware values without shifting to the machine's timezone.
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).date().isoformat()
