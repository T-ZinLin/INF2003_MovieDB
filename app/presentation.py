"""Exact, HTML-escaped-by-Jinja presentation of native MongoDB values."""

import re
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

from bson import Decimal128
from jinja2 import Undefined
from markupsafe import Markup
from .country_flags import country_flag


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


# --- Readable display -------------------------------------------------------
# Rounded figures expose their exact value to hover, keyboard and touch users.
# Missing values keep the profile_value wording exactly.

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _missing(value):
    return value is None or isinstance(value, Undefined)


def _as_decimal(value):
    """Return a finite Decimal for numeric input, otherwise None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, Decimal128):
        value = value.to_decimal()
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        value = Decimal(repr(value))
    if isinstance(value, Decimal) and value.is_finite():
        return value
    return None


def _rounded(value, places):
    # A wide local context keeps very large reported totals exact while rounding.
    with localcontext() as context:
        context.prec = 200
        try:
            result = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return None
    return result + 0 if result == 0 else result  # never show "-0"


def _with_title(exact, shown):
    if shown == exact:
        return shown
    return Markup(
        '<button type="button" class="exact-value" data-exact="{}" '
        'aria-label="{}; exact value {}">'
        '<span class="num" title="{}">{}</span></button>'
    ).format(exact, shown, exact, exact, shown)


def _number(value, places, scale=1, suffix=""):
    if _missing(value):
        return profile_value(value)
    number = _as_decimal(value)
    if number is None:
        return profile_value(value)
    result = _rounded(number * scale, places)
    if result is None:
        return profile_value(value)
    return _with_title(profile_value(value), f"{result:,.{places}f}{suffix}")


def count(value):
    """Whole counts with thousands separators: 34495 -> 34,495."""
    return _number(value, 0)


def money(value):
    """Totals, averages and differences of reported amounts, to the unit."""
    return _number(value, 0)


def usd(value):
    """Full reported US-dollar amounts; retain exact decimals in the tooltip."""
    number = None if _missing(value) else _as_decimal(value)
    if number is None:
        return profile_value(value)
    result = _rounded(number, 0)
    if result is None:
        return profile_value(value)
    shown = f"US${result:,.0f}"
    return shown if number == result else _with_title(profile_value(value), shown)


def financial_summary(rows):
    """Combine disjoint annual totals, without another query or NULL-to-zero."""
    summary = {}
    with localcontext() as context:
        context.prec = 200
        for field in ("budget", "revenue"):
            values = [r[f"total_reported_{field}"] for r in rows
                      if r[f"total_reported_{field}"] is not None]
            summary[field] = sum((Decimal(v) for v in values), Decimal(0)) if values else None
            summary[field + "_count"] = sum(r[f"{field}_known_movie_count"] for r in rows)
    summary["movie_count"] = sum(r["movie_count"] for r in rows)
    return summary


def average(value):
    """Rating and popularity averages to two decimal places."""
    return _number(value, 2)


def percent(value):
    """A ratio as a whole percentage: 2.3412 -> 234%."""
    return _number(value, 0, scale=100, suffix="%")


def roi_percent(value):
    """Two-decimal ROI percentage with an exact, explicitly labelled ratio."""
    number = None if _missing(value) else _as_decimal(value)
    if number is None:
        return profile_value(value)
    with localcontext() as context:
        context.prec = 200
        percentage = number * 100
        shown = f"{_rounded(percentage, 2):,.2f}%"
    tip = f"Exact ROI: {percentage:f}%; ratio: {number:f}"
    return Markup(
        '<button type="button" class="exact-value" data-exact="{}" data-tip="{}" '
        'aria-label="{}; {}" title="{}"><span class="num">{}</span></button>'
    ).format(number, tip, shown, tip, tip, shown)


def rating(value):
    """Audience ratings in lists and the profile meter: 8.364 -> 8.4."""
    return _number(value, 1)


def rating_percent(value):
    """0-100 width for a rating meter out of 10; None when there is no rating."""
    number = None if _missing(value) else _as_decimal(value)
    if number is None:
        return None
    return float(min(max(number, Decimal(0)), Decimal(10)) * 10)


# --- TMDB images --------------------------------------------------------------
# Only stored file names like "/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg" become URLs;
# anything else falls back to the local placeholder.
_TMDB_PATH = re.compile(r"/[A-Za-z0-9_-]{1,100}\.(?:jpg|jpeg|png|webp)")
TMDB_SIZES = {"w92", "w185", "w342", "w780", "w1280"}


def tmdb_image(path, size="w342"):
    if size not in TMDB_SIZES or not isinstance(path, str) or not _TMDB_PATH.fullmatch(path):
        return None
    return f"https://image.tmdb.org/t/p/{size}{path}"


def _calendar_date(value):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def display_date(value):
    """<time datetime="2010-07-15">15 Jul 2010</time>, read as UTC for datetimes."""
    if _missing(value):
        return profile_value(value)
    day = _calendar_date(value)
    if day is None:
        return profile_value(value)
    return Markup('<time datetime="{}">{} {} {}</time>').format(
        day.isoformat(), day.day, _MONTHS[day.month - 1], day.year)


def release_year(value):
    """<time datetime="2010-07-15">2010</time>; empty when there is no date."""
    day = None if _missing(value) else _calendar_date(value)
    if day is None:
        return ""
    return Markup('<time datetime="{}">{}</time>').format(day.isoformat(), day.year)


def runtime(value):
    """148 -> 148 min. Zero stays zero; missing keeps its wording."""
    if _missing(value) or _as_decimal(value) is None:
        return profile_value(value)
    return f"{profile_value(value)} min"


LANGUAGE_NAMES = {
    "af": "Afrikaans", "ar": "Arabic", "bg": "Bulgarian", "bn": "Bengali", "ca": "Catalan",
    "cn": "Cantonese", "cs": "Czech", "da": "Danish", "de": "German", "el": "Greek",
    "en": "English", "es": "Spanish", "et": "Estonian", "fa": "Persian", "fi": "Finnish",
    "fr": "French", "he": "Hebrew", "hi": "Hindi", "hr": "Croatian", "hu": "Hungarian",
    "id": "Indonesian", "is": "Icelandic", "it": "Italian", "ja": "Japanese", "ka": "Georgian",
    "kn": "Kannada", "ko": "Korean", "lt": "Lithuanian", "lv": "Latvian", "ml": "Malayalam",
    "mr": "Marathi", "ms": "Malay", "nb": "Norwegian Bokmål", "nl": "Dutch", "no": "Norwegian",
    "pa": "Punjabi", "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian",
    "sk": "Slovak", "sl": "Slovenian", "sr": "Serbian", "sv": "Swedish", "sw": "Swahili",
    "ta": "Tamil", "te": "Telugu", "th": "Thai", "tl": "Tagalog", "tr": "Turkish",
    "uk": "Ukrainian", "ur": "Urdu", "vi": "Vietnamese", "xx": "No language", "zh": "Chinese",
}


def language_name(value):
    """'en' -> 'English (en)'; unknown codes are shown as stored."""
    if _missing(value):
        return profile_value(value)
    code = str(value)
    name = LANGUAGE_NAMES.get(code.strip().lower())
    return f"{name} ({code})" if name else code


DISPLAY_FILTERS = {
    "country_flag": country_flag,
    "count": count, "money": money, "usd": usd, "average": average, "percent": percent,
    "roi_percent": roi_percent,
    "display_date": display_date, "runtime": runtime, "language_name": language_name,
    "rating": rating, "rating_percent": rating_percent, "tmdb_image": tmdb_image, "release_year": release_year,
}


def display(value, kind=None):
    """Format by name, for macros whose callers choose the format: value|display('money')."""
    return DISPLAY_FILTERS.get(kind, profile_value)(value)


DISPLAY_FILTERS["display"] = display
