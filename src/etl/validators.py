"""Scalar cleaning, deterministic selection scores, and review flags."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

try:
    from .parsers import clean_text
except ImportError:
    from parsers import clean_text

MOVIE_COLUMNS = [
    'movie_id', 'title', 'original_title', 'release_date', 'runtime', 'overview',
    'tagline', 'status', 'adult', 'budget', 'revenue', 'popularity', 'vote_average',
    'vote_count', 'original_language', 'imdb_id', 'homepage', 'poster_path',
    'backdrop_path',
]
MULTI_COLUMNS = ['genres', 'production_companies', 'production_countries',
                 'spoken_languages', 'keywords']
RAW_COLUMNS = ['id' if c == 'movie_id' else c for c in MOVIE_COLUMNS] + MULTI_COLUMNS
INTEGER_FIELDS = {'budget', 'revenue', 'runtime', 'vote_count'}
NUMERIC_FIELDS = INTEGER_FIELDS | {'popularity', 'vote_average'}
ZERO_UNKNOWN = {'budget', 'revenue', 'runtime'}
SPAM_PATTERN = re.compile(
    r'car rental.*(?:customer|service)|customer.*service.*(?:phone|number)', re.I
)
MOJIBAKE_PATTERN = re.compile(r'Ã.|Â[\u0080-\u00bf]|â€|ðŸ')


def parse_movie_id(raw):
    value = clean_text(raw)
    if value is None or not re.fullmatch(r'\+?\d+', value):
        return None
    value = int(value)
    return value if value > 0 else None


def clean_scalar(field, raw):
    """Return (typed value, validation code). A bad scalar does not reject a movie."""
    value = clean_text(raw)
    if value is None:
        return None, None
    if field in NUMERIC_FIELDS:
        try:
            if field in INTEGER_FIELDS:
                if not re.fullmatch(r'[+-]?\d+', value):
                    return None, 'invalid_integer'
                number = int(value)  # Python integers preserve values above 32 bits.
            else:
                number = Decimal(value)
                if not number.is_finite():
                    return None, 'invalid_numeric'
        except (ValueError, InvalidOperation):
            return None, 'invalid_numeric'
        if number < 0:
            return None, 'negative_' + field
        if field == 'vote_average' and number > 10:
            return None, 'vote_average_out_of_range'
        if field in ZERO_UNKNOWN and number == 0:
            return None, None
        return number, None
    if field == 'adult':
        if value == 'True':
            return True, None
        if value == 'False':
            return False, None
        return None, 'invalid_boolean'
    if field == 'release_date':
        try:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                raise ValueError('Date must be YYYY-MM-DD')
            return date.fromisoformat(value), None
        except ValueError:
            return None, 'invalid_release_date'
    return value, None


def selection_rank(row):
    """23 equal-weight useful fields; zero unknowns/invalid scalars score zero.

    False and valid rating/vote/popularity zeros are populated values. IDs never
    add completeness. Text null-like literals are preserved and count as text.
    """
    score = 0
    values = {}
    for field in RAW_COLUMNS:
        if field == 'id':
            continue
        value, _ = clean_scalar(field, row[field])
        score += value is not None
        if field in ('vote_count', 'popularity'):
            values[field] = value
    return (score,
            values['vote_count'] if values['vote_count'] is not None else -1,
            values['popularity'] if values['popularity'] is not None else Decimal(-1))


def clean_movie(row, movie_id, as_of):
    movie = {'movie_id': movie_id}
    issues = []
    for field in MOVIE_COLUMNS[1:]:
        value, code = clean_scalar(field, row[field])
        movie[field] = value
        if code:
            issues.append((field, code, row[field], 'Set invalid scalar to null; movie retained.'))
    for field, threshold in [('runtime', 600), ('budget', 500_000_000),
                             ('revenue', 3_000_000_000)]:
        value = movie[field]
        if value is not None and value > threshold:
            issues.append((field, 'extreme_' + field, row[field],
                           f'Above review threshold {threshold}; value retained.'))
    if movie['release_date']:
        if movie['release_date'] > as_of:
            issues.append(('release_date', 'future_release', row['release_date'],
                           f'After fixed review date {as_of}; date retained.'))
        if movie['release_date'] < date(1888, 1, 1):
            issues.append(('release_date', 'unusually_early_release', row['release_date'],
                           'Before 1888-01-01; date retained.'))
    if movie['title'] and SPAM_PATTERN.search(movie['title']):
        issues.append(('title', 'suspicious_title', row['title'],
                       'Service/spam phrase heuristic; title and movie retained.'))
    if movie['vote_count'] == 0 and (movie['vote_average'] or 0) > 0:
        issues.append(('vote_average', 'positive_rating_without_votes', row['vote_average'],
                       'Positive rating with zero votes; both retained.'))
    if (movie['vote_count'] or 0) > 0 and movie['vote_average'] == 0:
        issues.append(('vote_average', 'zero_rating_with_votes', row['vote_average'],
                       'Zero rating with positive votes; both retained.'))
    for field in RAW_COLUMNS:
        raw = row[field]
        if '\ufffd' in raw:
            issues.append((field, 'replacement_character', raw, 'Preserved; no encoding repair.'))
        if MOJIBAKE_PATTERN.search(raw):
            issues.append((field, 'possible_mojibake', raw, 'Heuristic only; text preserved.'))
        if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', raw):
            issues.append((field, 'control_character', raw, 'Preserved for review.'))
    return movie, issues
