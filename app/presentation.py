"""Exact, HTML-escaped-by-Jinja presentation of native MongoDB values."""

from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

from bson import Decimal128
from jinja2 import Undefined
from markupsafe import Markup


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
# Rounded figures for people; the exact stored value stays in a title="" so
# nothing is lost. Missing values keep the profile_value wording exactly.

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
    return Markup('<span class="num" title="{}">{}</span>').format(exact, shown)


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


def average(value):
    """Rating and popularity averages to two decimal places."""
    return _number(value, 2)


def percent(value):
    """A ratio as a whole percentage: 2.3412 -> 234%."""
    return _number(value, 0, scale=100, suffix="%")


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
    "count": count, "money": money, "average": average, "percent": percent,
    "display_date": display_date, "runtime": runtime, "language_name": language_name,
}


def display(value, kind=None):
    """Format by name, for macros whose callers choose the format: value|display('money')."""
    return DISPLAY_FILTERS.get(kind, profile_value)(value)


DISPLAY_FILTERS["display"] = display
