"""Stream processed CSVs into lossless LOAD DATA transport files. No DB access.

The processed files are read only. Run from any directory with Python 3.10+.
Output is published only after all nine files pass validation; an existing output
directory is never overwritten. Failed staging directories are kept for review.
"""

import argparse
import csv
import hashlib
import json
import re
import tempfile
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOVIE_COLUMNS = (
    'movie_id', 'title', 'original_title', 'release_date', 'runtime', 'overview',
    'tagline', 'status', 'adult', 'budget', 'revenue', 'popularity', 'vote_average',
    'vote_count', 'original_language', 'imdb_id', 'homepage', 'poster_path', 'backdrop_path')
TABLES = (
    ('Movie', 'movies', MOVIE_COLUMNS),
    ('Genre', 'genres', ('genre_id', 'name')),
    ('Production_Company', 'production_companies', ('company_id', 'name')),
    ('Country', 'countries', ('country_id', 'name')),
    ('Language', 'languages', ('language_id', 'name')),
    ('Movie_Genre', 'movie_genres', ('movie_id', 'genre_id')),
    ('Movie_Company', 'movie_companies', ('movie_id', 'company_id')),
    ('Movie_Country', 'movie_countries', ('movie_id', 'country_id')),
    ('Movie_Language', 'movie_languages', ('movie_id', 'language_id')),
)
DECIMALS = {'popularity': (20, 16), 'vote_average': (5, 3)}
UINT_MAX = 2**32 - 1
BIGUINT_MAX = 2**64 - 1
ESCAPES = str.maketrans({'\\': r'\\', '\0': r'\0', '\b': r'\b', '\t': r'\t',
                          '\n': r'\n', '\r': r'\r', '\x1a': r'\Z'})


def decimal_fits(raw, precision, scale):
    """Exact numeric fit without float conversion or context-dependent rounding."""
    try:
        value = Decimal(raw)
    except InvalidOperation:
        return False
    if not value.is_finite() or value.copy_abs() >= 10 ** (precision - scale):
        return False
    digits, exponent = value.as_tuple().digits, value.as_tuple().exponent
    extra = -scale - exponent
    return extra <= 0 or not any(digits[-extra:])


def encode_field(value):
    # Empty CSV cells are ETL NULLs. Literal NULL, NA and backslash-N stay text.
    return r'\N' if value == '' else value.translate(ESCAPES)


def validate_value(column, raw):
    """Validate scalar conversions; only adult changes its transport spelling."""
    if raw == '':
        if column.endswith('_id') and column not in ('imdb_id',):
            raise ValueError(f'{column}: missing required ID')
        if column in ('title', 'name'):
            raise ValueError(f'{column}: missing required label')
        return raw
    if column in DECIMALS:
        if not decimal_fits(raw, *DECIMALS[column]) or Decimal(raw) < 0:
            raise ValueError(f'{column}: value does not fit exact DECIMAL')
        if column == 'vote_average' and Decimal(raw) > 10:
            raise ValueError('vote_average exceeds 10')
    elif column in ('movie_id', 'genre_id', 'company_id', 'country_id', 'language_id',
                    'budget', 'revenue', 'runtime', 'vote_count'):
        maximum = BIGUINT_MAX if column in ('movie_id', 'budget', 'revenue') else UINT_MAX
        if not re.fullmatch(r'[0-9]+', raw) or int(raw) > maximum:
            raise ValueError(f'{column}: invalid unsigned integer')
        if column.endswith('_id') and int(raw) == 0:
            raise ValueError(f'{column}: ID must be positive')
    elif column == 'adult':
        if raw not in ('True', 'False'):
            raise ValueError('adult: expected True, False or empty')
        return '1' if raw == 'True' else '0'
    elif column == 'release_date':
        parsed = date.fromisoformat(raw)
        if parsed.year < 1000 or parsed.isoformat() != raw:
            raise ValueError('release_date: expected MySQL DATE in YYYY-MM-DD form')
    return raw


def convert_file(source, destination, columns):
    count = 0
    with source.open(encoding='utf-8', newline='') as reader_file, \
            destination.open('x', encoding='utf-8', newline='') as writer:
        reader = csv.reader(reader_file, strict=True)
        if next(reader, None) != list(columns):
            raise ValueError(f'{source.name}: unexpected header/order')
        writer.write('\t'.join(columns) + '\n')
        for count, row in enumerate(reader, 1):
            if len(row) != len(columns):
                raise ValueError(f'{source.name} record {count}: invalid column count')
            try:
                values = [encode_field(validate_value(col, raw)) for col, raw in zip(columns, row)]
            except ValueError as exc:
                raise ValueError(f'{source.name} record {count}: {exc}') from exc
            writer.write('\t'.join(values) + '\n')
    return count


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def prepare(source_dir, output_dir):
    source_dir, output_dir = source_dir.resolve(), output_dir.resolve()
    if output_dir == source_dir or source_dir in output_dir.parents:
        raise ValueError('Output must be outside the processed input directory')
    if output_dir.exists():
        raise FileExistsError(f'Refusing to overwrite {output_dir}; choose a fresh output directory')
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.import-stage-', dir=output_dir.parent))
    manifest = {'format': 'UTF-8 escaped TSV, LF, header, empty enclosure, backslash escape',
                'files': {}}
    for table, stem, columns in TABLES:
        source, destination = source_dir / f'{stem}.csv', stage / f'{stem}.tsv'
        before = sha256(source)
        count = convert_file(source, destination, columns)
        if sha256(source) != before:
            raise RuntimeError(f'{source.name} changed during conversion; stop the ETL and retry')
        manifest['files'][stem] = {'table': table, 'rows': count, 'source_sha256': before,
                                  'transport_sha256': sha256(destination)}
        print(f'{table}: {count:,} rows validated and prepared', flush=True)
    (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    stage.rename(output_dir)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=ROOT / 'data/processed')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data/import')
    args = parser.parse_args()
    prepare(args.input_dir, args.output_dir)
