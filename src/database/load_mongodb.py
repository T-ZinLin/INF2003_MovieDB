"""Prepare validated BSON from existing ETL CSVs, then insert into a NEW collection.

Default preparation is a 100-movie sample. Full preparation and full insertion
each require an explicit flag. Never replaces, resumes, drops or promotes a
MongoDB collection. SQLite is disposable disk-backed join storage, not a new
application database. No ETL, MySQL access or MongoDB analytics is performed.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import struct
import sys
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, DecimalException
from pathlib import Path

from bson import BSON, Decimal128, Int64
from bson.codec_options import CodecOptions
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from pymongo.write_concern import WriteConcern

try:
    from .prepare_import import ROOT, MOVIE_COLUMNS, sha256
except ImportError:
    from prepare_import import ROOT, MOVIE_COLUMNS, sha256

MAX_BSON = 16 * 1024 * 1024
BATCH_BYTES = 8 * 1024 * 1024
EXPECTED_MOVIES = 1_499_494
MAX_SAMPLE = 10_000
FORMAT_VERSION = 1
NOSQL_COLUMNS = ('movie_id', 'title', 'overview', 'genres_raw', 'genres_clean_json',
                 'production_companies_raw', 'production_countries_raw',
                 'spoken_languages_raw', 'keywords')
AUDIT_COLUMNS = ('movie_id', 'source_row', 'raw_company_string', 'parsed_companies',
                 'parse_status', 'parse_reason')
ASSOCIATIONS = (
    ('genres', 'genre_id', 'genres', 'movie_genres'),
    ('production_companies', 'company_id', 'production_companies', 'movie_companies'),
    ('production_countries', 'country_id', 'countries', 'movie_countries'),
    ('spoken_languages', 'language_id', 'languages', 'movie_languages'),
)
TEXT_FIELDS = ('title', 'original_title', 'overview', 'tagline', 'status',
               'original_language', 'imdb_id', 'homepage', 'poster_path', 'backdrop_path')
RAW_FIELDS = ('genres_raw', 'production_companies_raw', 'production_countries_raw',
              'spoken_languages_raw')


def log(message):
    print(message, flush=True)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(raw, field, bits=32, minimum=0, nullable=True):
    if raw == '' and nullable:
        return None
    require(bool(re.fullmatch(r'[0-9]+', raw)), f'{field}: expected integer')
    value = int(raw)
    require(minimum <= value <= 2**(bits - 1) - 1,
            f'{field}: outside signed Int{bits} range or below {minimum}')
    return Int64(value) if bits == 64 else value


def movie_id(raw):
    return integer(raw, 'movie_id', 64, 1, False)


def decimal128(raw, field, maximum=None):
    if raw == '':
        return None
    try:
        value = Decimal(raw)
        require(value.is_finite() and value >= 0, f'{field}: expected finite nonnegative decimal')
        require(maximum is None or value <= maximum, f'{field}: exceeds {maximum}')
        result = Decimal128(raw)  # traps inexact conversions; never goes through float
        require(result.to_decimal() == value, f'{field}: inexact Decimal128 conversion')
        return result
    except DecimalException as exc:
        raise ValueError(f'{field}: cannot represent exact Decimal128') from exc


def labels_json(raw, field):
    try:
        labels = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError(f'{field}: invalid JSON') from exc
    require(isinstance(labels, list) and all(isinstance(v, str) and v.strip() for v in labels),
            f'{field}: expected array of nonempty labels')
    require(len(labels) == len(set(labels)), f'{field}: repeated label')
    return labels


def build_document(movie, source, arrays, audit):
    """Convert one already-joined movie; reject inconsistencies, never clean again."""
    identity = movie_id(movie['movie_id'])
    require(movie_id(source['movie_id']) == identity, 'source identity mismatch')
    require(bool(movie['title'].strip()), 'title: missing title')
    for field in ('title', 'overview'):
        require(movie[field] == source[field], f'{field}: movie/source mismatch')
    require(set(labels_json(source['genres_clean_json'], 'genres_clean_json')) ==
            {v['name'] for v in arrays['genres']}, 'genres: source/junction mismatch')
    doc = {'_id': identity, 'schema_version': 1}
    doc.update({field: movie[field] if movie[field] != '' else None for field in TEXT_FIELDS})
    raw_date = movie['release_date']
    doc['release_date'] = None
    if raw_date:
        parsed = date.fromisoformat(raw_date)
        require(parsed.isoformat() == raw_date, 'release_date: expected YYYY-MM-DD')
        doc['release_date'] = datetime(parsed.year, parsed.month, parsed.day, tzinfo=timezone.utc)
    doc['runtime'] = integer(movie['runtime'], 'runtime', minimum=1)
    require(movie['adult'] in ('', 'True', 'False'), 'adult: expected True/False/empty')
    doc['adult'] = None if movie['adult'] == '' else movie['adult'] == 'True'
    doc['ratings'] = {'vote_average': decimal128(movie['vote_average'], 'vote_average', 10),
                      'vote_count': integer(movie['vote_count'], 'vote_count')}
    doc['popularity'] = decimal128(movie['popularity'], 'popularity')
    doc['financials'] = {field: integer(movie[field], field, 64, 1)
                         for field in ('budget', 'revenue')}
    for field, key, _, _ in ASSOCIATIONS:
        values = arrays[field]
        ids = [integer(str(v[key]), key, 32, 1, False) for v in values]
        require(len(ids) == len(set(ids)), f'{field}: duplicate association ID')
        require(all(isinstance(v['name'], str) and v['name'].strip() for v in values),
                f'{field}: empty label')
        doc[field] = sorted(values, key=lambda item: item[key])
    if source['keywords'] != '':
        doc['keywords'] = {'source_text': source['keywords']}
    doc['source'] = {field: source[field] for field in RAW_FIELDS}
    raw_company = source['production_companies_raw']
    companies = arrays['production_companies']
    if raw_company.strip():
        require(audit is not None, 'nonempty company field has no audit')
        require(movie_id(audit['movie_id']) == identity, 'audit identity mismatch')
        require(raw_company == audit['raw_company_string'], 'company raw/audit mismatch')
        status = audit['parse_status']
        require(status in ('SAFE', 'HEURISTIC', 'AMBIGUOUS'), 'unknown company parse status')
        require(bool(audit['parse_reason']), 'company parse reason missing')
        if status == 'AMBIGUOUS':
            require(not companies, 'AMBIGUOUS movie has forbidden company links')
        else:
            accepted = labels_json(audit['parsed_companies'], 'parsed_companies')
            require(bool(accepted) and set(accepted) == {v['name'] for v in companies},
                    'accepted company audit/junction mismatch')
        doc['source']['company_parse'] = {
            'status': status, 'reason': audit['parse_reason'],
            'source_row': integer(audit['source_row'], 'source_row', 64, 1, False)}
    else:
        require(audit is None and not companies, 'empty company field has audit/links')
    return doc


def file_stamp(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def csv_rows(path, columns, files, progress):
    """Hash the exact bytes read, including quoted/multiline CSV fields."""
    csv.field_size_limit(MAX_BSON)
    before = file_stamp(path)
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        def lines():
            for raw in stream:
                digest.update(raw)
                yield raw.decode('utf-8')
        reader = csv.reader(lines(), strict=True)
        try:
            require(next(reader, None) == list(columns), f'{path.name}: unexpected header/order')
            for count, row in enumerate(reader, 1):
                require(len(row) == len(columns), f'{path.name} record {count}: invalid column count')
                yield count, dict(zip(columns, row))
                if count % 250_000 == 0:
                    progress(f'{path.name}: scanned {count:,} records')
        except (csv.Error, UnicodeError) as exc:
            raise ValueError(f'{path.name} near record {count + 1}: invalid UTF-8/CSV') from exc
    require(file_stamp(path) == before, f'{path.name}: changed during read; stop ETL and retry')
    files[path.name] = {'path': str(path), 'rows_scanned': count, 'sha256': digest.hexdigest()}
    progress(f'{path.name}: scanned {count:,} records; fingerprint recorded')


def save_json(path, content):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(content, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def schema():
    """Type contract only; cross-file identity/provenance checks run in preparation."""
    def scalar(kind, nullable=True, **extra):
        return {'bsonType': [kind, 'null'] if nullable else kind, **extra}
    def obj(properties, required=None):
        return {'bsonType': 'object', 'properties': properties,
                'required': list(properties) if required is None else required}
    props = {field: scalar('string') for field in TEXT_FIELDS}
    props.update({'_id': scalar('long', False, minimum=1),
                  'schema_version': scalar('int', False, enum=[1]),
                  'title': scalar('string', False, minLength=1),
                  'release_date': scalar('date'), 'runtime': scalar('int', minimum=1),
                  'adult': scalar('bool'), 'popularity': scalar('decimal', minimum=0),
                  'ratings': obj({'vote_average': scalar('decimal', minimum=0, maximum=10),
                                  'vote_count': scalar('int', minimum=0)}),
                  'financials': obj({k: scalar('long', minimum=1) for k in ('budget', 'revenue')})})
    for field, key, _, _ in ASSOCIATIONS:
        props[field] = {'bsonType': 'array', 'uniqueItems': True, 'items': obj({
            key: scalar('int', False, minimum=1), 'name': scalar('string', False, minLength=1)})}
    source = {field: scalar('string', False) for field in RAW_FIELDS}
    source['company_parse'] = obj({
        'status': scalar('string', False, enum=['SAFE', 'HEURISTIC', 'AMBIGUOUS']),
        'reason': scalar('string', False, minLength=1),
        'source_row': scalar('long', False, minimum=1)})
    props['source'] = obj(source, list(RAW_FIELDS))
    required = list(props)
    props['keywords'] = obj({'source_text': scalar('string', False, minLength=1)})
    return {'$jsonSchema': obj(props, required)}


def prepare(input_dir, audit_file, work_dir, *, sample_size=100, ids=None,
            full=False, expected_count=EXPECTED_MOVIES, progress=log):
    require(not full or ids is None, '--full cannot be combined with movie IDs')
    require(full or (ids is not None or 1 <= sample_size <= MAX_SAMPLE), 'invalid sample size')
    wanted = None if ids is None else {movie_id(str(i)) for i in ids}
    require(ids is None or (0 < len(wanted) == len(ids) <= MAX_SAMPLE), 'movie IDs must be unique; sample limit 10,000')
    input_dir, audit_file, work_dir = map(lambda p: Path(p).resolve(), (input_dir, audit_file, work_dir))
    require(work_dir != input_dir and input_dir not in work_dir.parents and
            work_dir != audit_file.parent and audit_file.parent not in work_dir.parents,
            'work directory must be outside processed/audit input directories')
    paths = [input_dir / 'movies.csv', input_dir / 'movie_nosql_source.csv', audit_file]
    paths += [input_dir / (stem + '.csv') for _, _, lookup, links in ASSOCIATIONS for stem in (lookup, links)]
    lock = input_dir.parent / '.etl.lock'
    require(not lock.exists(), 'ETL lock exists; use a stable completed snapshot')
    stamps = {p: file_stamp(p) for p in paths}
    work_dir.mkdir(parents=True, exist_ok=False)
    manifest_path = work_dir / 'manifest.json'
    manifest = {'format_version': FORMAT_VERSION, 'status': 'PREPARING',
                'mode': 'full' if full else 'sample', 'files': {}}
    save_json(manifest_path, manifest)
    db = sqlite3.connect(work_dir / 'joins.sqlite')
    try:
        db.executescript('''
            PRAGMA foreign_keys=ON;
            PRAGMA cache_size=-32768;
            PRAGMA temp_store=FILE;
            CREATE TABLE movies (id INTEGER PRIMARY KEY, payload TEXT NOT NULL);
            CREATE TABLE source (id INTEGER PRIMARY KEY REFERENCES movies(id), payload TEXT NOT NULL);
            CREATE TABLE audit (id INTEGER PRIMARY KEY REFERENCES movies(id), payload TEXT NOT NULL);
            CREATE TABLE labels (kind TEXT, id INTEGER, name TEXT NOT NULL,
                PRIMARY KEY(kind,id), UNIQUE(kind,name)) WITHOUT ROWID;
            CREATE TABLE links (kind TEXT, movie_id INTEGER REFERENCES movies(id), label_id INTEGER,
                PRIMARY KEY(kind,movie_id,label_id),
                FOREIGN KEY(kind,label_id) REFERENCES labels(kind,id)) WITHOUT ROWID;
        ''')
        selected = set() if not full else None

        def ingest(path, columns, operation):
            for number, row in csv_rows(path, columns, manifest['files'], progress):
                try:
                    operation(row)
                except (ValueError, sqlite3.IntegrityError) as exc:
                    raise ValueError(f'{path.name} record {number} movie_id={row.get("movie_id", "n/a")}: {exc}') from exc
                if number % 25_000 == 0:
                    db.commit()
            db.commit()

        def add_movie(row):
            identity = movie_id(row['movie_id'])
            keep = full or (identity in wanted if wanted is not None else
                            identity in selected or len(selected) < sample_size)
            if keep:
                db.execute('INSERT INTO movies VALUES (?,?)', (identity, json.dumps(row)))
                if selected is not None:
                    selected.add(identity)
        ingest(paths[0], MOVIE_COLUMNS, add_movie)
        count = db.execute('SELECT count(*) FROM movies').fetchone()[0]
        if full:
            require(count == expected_count, f'expected {expected_count:,} movies, found {count:,}')
        elif wanted is not None:
            require(selected == wanted, f'missing requested movie IDs: {sorted(wanted - selected)}')
        require(count > 0, 'no movies selected')

        for table, path, columns in (('source', paths[1], NOSQL_COLUMNS), ('audit', audit_file, AUDIT_COLUMNS)):
            def add_payload(row):
                identity = movie_id(row['movie_id'])
                if full or identity in selected:
                    db.execute(f'INSERT INTO {table} VALUES (?,?)', (identity, json.dumps(row)))
            ingest(path, columns, add_payload)
        missing = db.execute('SELECT m.id FROM movies m LEFT JOIN source s ON s.id=m.id WHERE s.id IS NULL LIMIT 1').fetchone()
        require(missing is None, f'movie missing NoSQL source: {missing}')

        for kind, key, lookup, junction in ASSOCIATIONS:
            def add_label(row):
                identity = integer(row[key], key, 32, 1, False)
                require(bool(row['name'].strip()), f'{lookup}: empty label')
                db.execute('INSERT INTO labels VALUES (?,?,?)', (kind, identity, row['name']))
            ingest(input_dir / (lookup + '.csv'), (key, 'name'), add_label)
            def add_link(row):
                identity = movie_id(row['movie_id'])
                if full or identity in selected:
                    label_id = integer(row[key], key, 32, 1, False)
                    db.execute('INSERT INTO links VALUES (?,?,?)', (kind, identity, label_id))
            ingest(input_dir / (junction + '.csv'), ('movie_id', key), add_link)

        # Source ordering is irrelevant: SQL key joins, then deterministic movie/label ID order.
        cursor = db.execute('SELECT m.id,m.payload,s.payload,a.payload FROM movies m '
                            'JOIN source s ON s.id=m.id LEFT JOIN audit a ON a.id=m.id ORDER BY m.id')
        digest, maximum, total_bytes = hashlib.sha256(), 0, 0
        association_counts = {kind: 0 for kind, _, _, _ in ASSOCIATIONS}
        with (work_dir / 'documents.bson').open('xb') as stream:
            for built, (identity, movie, source, audit) in enumerate(cursor, 1):
                arrays = {}
                for kind, key, _, _ in ASSOCIATIONS:
                    # The junction key order permits a per-movie seek; ordering by
                    # l.id can make SQLite scan every company label for each movie.
                    rows = db.execute('SELECT l.id,l.name FROM links j JOIN labels l '
                                      'ON l.kind=j.kind AND l.id=j.label_id '
                                      'WHERE j.kind=? AND j.movie_id=? ORDER BY j.label_id', (kind, identity))
                    arrays[kind] = [{key: i, 'name': name} for i, name in rows]
                    association_counts[kind] += len(arrays[kind])
                try:
                    document = build_document(json.loads(movie), json.loads(source), arrays,
                                              json.loads(audit) if audit else None)
                    encoded = BSON.encode(document)
                    require(len(encoded) <= MAX_BSON, 'document exceeds 16 MiB BSON limit')
                except (ValueError, OverflowError) as exc:
                    raise ValueError(f'movie_id={identity}: {exc}') from exc
                stream.write(encoded)
                digest.update(encoded)
                maximum = max(maximum, len(encoded))
                total_bytes += len(encoded)
                if built % 25_000 == 0:
                    progress(f'Built {built:,}/{count:,} documents')
        require(not lock.exists() and all(file_stamp(p) == stamps[p] for p in paths),
                'input snapshot changed during preparation; stop ETL and use a new work directory')
        manifest.update(status='READY', document_count=count, bson_sha256=digest.hexdigest(),
                        bson_bytes=total_bytes, largest_document_bytes=maximum,
                        association_counts=association_counts,
                        selected_movie_ids=sorted(selected) if selected is not None else None)
        save_json(manifest_path, manifest)
        progress(f'READY: {count:,} validated documents in {work_dir}; no MongoDB writes')
        return manifest
    except BaseException as exc:
        manifest.update(status='FAILED', error=str(exc))
        save_json(manifest_path, manifest)
        raise
    finally:
        db.close()


def document_batches(path, batch_size):
    batch, size = [], 0
    with path.open('rb') as stream:
        while header := stream.read(4):
            require(len(header) == 4, 'truncated BSON header')
            length = struct.unpack('<i', header)[0]
            require(5 <= length <= MAX_BSON, 'invalid BSON document length')
            payload = stream.read(length - 4)
            require(len(payload) == length - 4, 'truncated BSON document')
            if batch and (len(batch) >= batch_size or size + length > BATCH_BYTES):
                yield batch
                batch, size = [], 0
            batch.append(BSON(header + payload).decode(codec_options=CodecOptions(tz_aware=True)))
            size += length
        if batch:
            yield batch


def load(work_dir, uri, database, collection, *, allow_full=False, batch_size=500, progress=log):
    require(1 <= batch_size <= 10_000, 'batch size must be 1..10,000')
    require(bool(re.fullmatch(r'[A-Za-z0-9_]+', database)) and
            database not in ('admin', 'config', 'local'), 'invalid/reserved database name')
    work_dir = Path(work_dir).resolve()
    manifest = json.loads((work_dir / 'manifest.json').read_text(encoding='utf-8'))
    require(manifest.get('status') == 'READY' and manifest.get('format_version') == FORMAT_VERSION,
            'preparation is not READY or has incompatible format')
    mode = manifest.get('mode')
    require(mode in ('sample', 'full'), 'invalid preparation mode')
    require(mode != 'full' or allow_full, 'full insertion requires --allow-full and approval')
    prefix = 'movies_stage_' if mode == 'full' else 'movies_sample_'
    require(bool(re.fullmatch(prefix + r'[A-Za-z0-9_]+', collection)),
            f'collection must start with {prefix}; main movies collection is never a load target')
    if mode == 'sample':
        require(database.startswith('inf2003_scratch'), 'samples require an inf2003_scratch* database')
        require(0 < manifest['document_count'] <= MAX_SAMPLE, 'sample exceeds safety limit')
    path = work_dir / 'documents.bson'
    require(sha256(path) == manifest['bson_sha256'] and path.stat().st_size == manifest['bson_bytes'],
            'prepared BSON fingerprint/size mismatch; do not load modified artifacts')
    report_path = work_dir / ('load_' + uuid.uuid4().hex + '.json')
    report = {'status': 'STARTING', 'database': database, 'collection': collection,
              'mode': mode, 'bson_sha256': manifest['bson_sha256'],
              'expected_documents': manifest['document_count'], 'acknowledged_documents': 0,
              'collection_created': False}
    save_json(report_path, report)  # URI deliberately never recorded (it may contain credentials).
    try:
        with MongoClient(uri, serverSelectionTimeoutMS=5000, retryWrites=False, tz_aware=True) as client:
            client.admin.command('ping')
            # create_collection fails if the namespace exists, even if empty; never upsert/drop/rename.
            target = client[database].create_collection(
                collection, validator=schema(), validationLevel='strict', validationAction='error',
                write_concern=WriteConcern(w=1, j=True))
            report.update(collection_created=True, status='LOADING')
            save_json(report_path, report)
            for batch in document_batches(path, batch_size):
                report['pending_batch'] = {'first_id': int(batch[0]['_id']),
                                           'last_id': int(batch[-1]['_id']), 'size': len(batch)}
                save_json(report_path, report)
                target.insert_many(batch, ordered=True)
                report['acknowledged_documents'] += len(batch)
                report.pop('pending_batch')
                save_json(report_path, report)
                progress(f'{database}.{collection}: acknowledged {report["acknowledged_documents"]:,}'
                         f'/{manifest["document_count"]:,}')
            report['actual_documents'] = target.count_documents({})
            require(report['acknowledged_documents'] == report['actual_documents'] == manifest['document_count'],
                    'post-load count mismatch; staging collection must not be published')
            report['status'] = 'COMPLETE'
    except BaseException as exc:
        report['status'] = 'FAILED'
        # Bulk errors can include entire documents; connection errors can include secrets.
        report['error_type'] = type(exc).__name__
        report['recovery'] = ('Inspect this namespace and pending batch; a failed batch may be partly written. '
                              'Retry only into a NEW named collection. No automatic cleanup or promotion.')
        save_json(report_path, report)
        if isinstance(exc, PyMongoError):
            raise RuntimeError(f'{type(exc).__name__}: load stopped; inspect {report_path}. '
                               'Existing/partial collections are never overwritten; retry with a fresh name.') from None
        raise
    save_json(report_path, report)
    progress(f'COMPLETE: {report_path}; collection remains unpublished')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    preparation = commands.add_parser('prepare', help='read-only CSV preparation; no MongoDB connection')
    preparation.add_argument('--input-dir', type=Path, default=ROOT / 'data/processed')
    preparation.add_argument('--audit-file', type=Path, default=ROOT / 'data/audit/company_parsing_audit.csv')
    preparation.add_argument('--work-dir', type=Path, required=True, help='new directory, never reused')
    selection = preparation.add_mutually_exclusive_group()
    selection.add_argument('--sample-size', type=int, default=100)
    selection.add_argument('--movie-ids', type=int, nargs='+')
    selection.add_argument('--full', action='store_true')
    preparation.add_argument('--expected-count', type=int, default=EXPECTED_MOVIES)
    insertion = commands.add_parser('load', help='insert prepared BSON into a fresh sample/staging collection')
    insertion.add_argument('--work-dir', type=Path, required=True)
    insertion.add_argument('--database', required=True)
    insertion.add_argument('--collection', required=True)
    insertion.add_argument('--batch-size', type=int, default=500)
    insertion.add_argument('--allow-full', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'prepare':
            prepare(args.input_dir, args.audit_file, args.work_dir, sample_size=args.sample_size,
                    ids=args.movie_ids, full=args.full, expected_count=args.expected_count)
        else:
            load(args.work_dir, os.environ.get('MONGODB_URI', 'mongodb://127.0.0.1:27017/?directConnection=true'),
                 args.database, args.collection, allow_full=args.allow_full, batch_size=args.batch_size)
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        print(f'STOPPED: {exc}', file=sys.stderr, flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
