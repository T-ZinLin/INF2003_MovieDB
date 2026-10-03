"""Chunked TMDB cleaning and CSV preparation. No database access.

Run from any working directory: python /path/to/src/etl/clean_tmdb.py
"""

import argparse
import csv
import hashlib
import json
import logging
import os
import tempfile
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import date
from pathlib import Path

try:
    from .parsers import clean_text, parse_companies, parse_labels
    from .validators import (MOVIE_COLUMNS, RAW_COLUMNS, MULTI_COLUMNS, ZERO_UNKNOWN,
                             clean_movie, parse_movie_id, selection_rank)
except ImportError:
    from parsers import clean_text, parse_companies, parse_labels
    from validators import (MOVIE_COLUMNS, RAW_COLUMNS, MULTI_COLUMNS, ZERO_UNKNOWN,
                            clean_movie, parse_movie_id, selection_rank)

ROOT = Path(__file__).resolve().parents[2]
LOG = logging.getLogger('tmdb_etl')
LOOKUPS = {
    'genres': ('genre_id', 'movie_genres'),
    'production_companies': ('company_id', 'movie_companies'),
    'countries': ('country_id', 'movie_countries'),
    'languages': ('language_id', 'movie_languages'),
}
NOSQL_COLUMNS = ['movie_id', 'title', 'overview', 'genres_raw', 'genres_clean_json',
                 'production_companies_raw', 'production_countries_raw',
                 'spoken_languages_raw', 'keywords']
COMPANY_AUDIT_COLUMNS = ['movie_id', 'source_row', 'raw_company_string',
                         'parsed_companies', 'parse_status', 'parse_reason']


def fingerprint(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_header(path):
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        header = next(csv.reader(f, strict=True))
    if len(header) != len(set(header)) or set(header) != set(RAW_COLUMNS):
        raise ValueError('Expected the 24 inspected columns; unexpected schema requires review.')
    return header


def iter_chunks(path, chunk_size):
    """No NA inference, dtype inference, or malformed-record skipping."""
    with path.open('r', encoding='utf-8-sig', errors='strict', newline='') as f:
        reader = csv.reader(f, strict=True)
        header = next(reader)
        chunk = []
        for source_row, values in enumerate(reader, 1):
            if len(values) != len(header):
                raise ValueError(f'Source data row {source_row}: expected {len(header)} fields, got {len(values)}.')
            chunk.append((source_row, dict(zip(header, values))))
            if len(chunk) == chunk_size:
                yield chunk
                chunk = []
        if chunk:
            yield chunk


@dataclass(slots=True)
class Candidate:
    source_row: int
    rank: tuple
    occurrences: int = 1


def select_winners(source, chunk_size):
    winners = {}
    raw_count = invalid_ids = 0
    for chunk in iter_chunks(source, chunk_size):
        for source_row, row in chunk:
            raw_count += 1
            movie_id = parse_movie_id(row['id'])
            if movie_id is None:
                invalid_ids += 1
                continue
            rank = selection_rank(row)
            old = winners.get(movie_id)
            if old is None:
                winners[movie_id] = Candidate(source_row, rank)
            else:
                old.occurrences += 1
                # Equal ranks retain the earliest source row, never the 'newest'.
                if rank > old.rank:
                    old.source_row, old.rank = source_row, rank
        LOG.info('Selection: %s raw records', f'{raw_count:,}')
    return winners, raw_count, invalid_ids


def make_writer(stack, path, columns):
    f = stack.enter_context(path.open('w', encoding='utf-8', newline=''))
    writer = csv.DictWriter(f, fieldnames=columns, lineterminator='\n')
    writer.writeheader()
    return writer


def duplicate_reason(rows):
    distinct = {tuple(row[c] for c in RAW_COLUMNS) for _, row in rows}
    if len(distinct) == 1:
        return 'identical_rows_keep_earliest'
    candidates = [(source_row, selection_rank(row)) for source_row, row in rows]
    for index, label in enumerate(['highest_completeness', 'highest_vote_count', 'highest_popularity']):
        best = max(rank[index] for _, rank in candidates)
        candidates = [(s, r) for s, r in candidates if r[index] == best]
        if len(candidates) == 1:
            return label
    return 'earliest_source_row_after_equal_score_votes_popularity'


def write_duplicate_audit(path, groups, winners, header):
    stats = Counter()
    with ExitStack() as stack:
        writer = make_writer(stack, path, ['movie_id', 'occurrences', 'differing_columns',
            'selected_source_row', 'selection_reason', 'selected_completeness',
            'selected_vote_count', 'selected_popularity', 'candidates_json',
            'differing_values_json'])
        for movie_id in sorted(groups):
            rows = groups[movie_id]
            unique_rows = {tuple(row[c] for c in header) for _, row in rows}
            differing = [c for c in header if len({row[c] for _, row in rows}) > 1]
            stats['identical_duplicate_extra_rows'] += len(rows) - len(unique_rows)
            stats['conflicting_duplicate_ids' if differing else 'identical_only_duplicate_ids'] += 1
            selected = winners[movie_id]
            candidates = [{'source_row': s, 'completeness': rank[0], 'vote_count': rank[1],
                           'popularity': str(rank[2])}
                          for s, row in rows for rank in [selection_rank(row)]]
            writer.writerow({'movie_id': movie_id, 'occurrences': len(rows),
                'differing_columns': json.dumps(differing, ensure_ascii=False),
                'selected_source_row': selected.source_row,
                'selection_reason': duplicate_reason(rows),
                'selected_completeness': selected.rank[0],
                'selected_vote_count': selected.rank[1],
                'selected_popularity': selected.rank[2],
                'candidates_json': json.dumps(candidates, ensure_ascii=False),
                'differing_values_json': json.dumps({c: [{'source_row': s, 'value': row[c]}
                    for s, row in rows] for c in differing}, ensure_ascii=False)})
    return stats


def write_cleaned(source, stage, winners, chunk_size, as_of, header):
    stats, flag_counts = Counter(), Counter()
    groups = defaultdict(list)
    vocabularies = {name: set() for name in LOOKUPS}
    duplicate_ids = {key for key, value in winners.items() if value.occurrences > 1}
    with ExitStack() as stack:
        movies = make_writer(stack, stage/'processed/movies.csv', MOVIE_COLUMNS)
        nosql = make_writer(stack, stage/'processed/movie_nosql_source.csv', NOSQL_COLUMNS)
        rejects = make_writer(stack, stage/'audit/rejected_movies.csv',
                              ['source_row', 'rejection_reason'] + header)
        issues = make_writer(stack, stage/'audit/validation_issues.csv',
                             ['movie_id', 'source_row', 'field', 'issue_code', 'raw_value', 'details'])
        company_audit = make_writer(stack, stage/'audit/company_parsing_audit.csv', COMPANY_AUDIT_COLUMNS)
        company_review = make_writer(stack, stage/'audit/company_parsing_review.csv', COMPANY_AUDIT_COLUMNS)
        company_heuristic = make_writer(stack, stage/'audit/company_parsing_heuristic.csv', COMPANY_AUDIT_COLUMNS)
        pending = {name: make_writer(stack, stage/f'{name}_links.tmp.csv', ['movie_id', 'name'])
                   for name in LOOKUPS}
        for chunk in iter_chunks(source, chunk_size):
            for source_row, row in chunk:
                movie_id = parse_movie_id(row['id'])
                if movie_id in duplicate_ids:
                    groups[movie_id].append((source_row, row))
                if movie_id is None:
                    rejects.writerow({'source_row': source_row, 'rejection_reason': 'invalid_movie_id', **row})
                    stats['rejected_movies'] += 1
                    stats['rejected_invalid_id'] += 1
                    continue
                if source_row != winners[movie_id].source_row:
                    continue
                if clean_text(row['title']) is None:
                    rejects.writerow({'source_row': source_row, 'rejection_reason': 'missing_or_whitespace_title', **row})
                    stats['rejected_movies'] += 1
                    stats['rejected_missing_title'] += 1
                    continue
                movie, flags = clean_movie(row, movie_id, as_of)
                movies.writerow(movie)
                stats['final_movies'] += 1
                for field in RAW_COLUMNS:
                    if row[field] != row[field].strip():
                        stats['fields_with_outer_whitespace'] += 1
                for field in sorted(ZERO_UNKNOWN):
                    if clean_text(row[field]) and movie[field] is None:
                        try:
                            if int(row[field].strip()) == 0:
                                stats[field + '_zeros_to_null'] += 1
                        except ValueError:
                            pass
                company_parse = parse_companies(row['production_companies'])
                labels = {
                    'genres': parse_labels(row['genres']),
                    'countries': parse_labels(row['production_countries']),
                    'languages': parse_labels(row['spoken_languages']),
                    # Ambiguity applies to the whole raw field. Do not infer
                    # even apparently safe identities from part of that field.
                    'production_companies': company_parse.companies if company_parse.status != 'AMBIGUOUS' else [],
                }
                for kind, names in labels.items():
                    vocabularies[kind].update(names)
                    for name in names:
                        pending[kind].writerow({'movie_id': movie_id, 'name': name})
                        stats[LOOKUPS[kind][1]] += 1
                for kind, raw_field in [('genres', 'genres'), ('countries', 'production_countries'),
                                        ('languages', 'spoken_languages')]:
                    raw_parts = [p.strip() for p in row[raw_field].split(', ') if p.strip()]
                    if len(raw_parts) > len(labels[kind]):
                        flags.append((raw_field, 'repeated_labels_removed', row[raw_field],
                                      'Removed repeated exact-case labels within this movie.'))
                    if row[raw_field] and any(not p.strip() for p in row[raw_field].split(', ')):
                        flags.append((raw_field, 'empty_label_fragment', row[raw_field],
                                      'Empty label fragments omitted; nonempty labels retained.'))
                if len(labels['countries']) > 10 or len(row['production_countries']) > 1000:
                    flags.append(('production_countries', 'suspicious_country_list', row['production_countries'],
                                  'More than 10 distinct labels or 1,000 characters; links retained.'))
                if company_parse.status is not None:
                    stats['company_rows_' + company_parse.status.lower()] += 1
                    reason = '; '.join(company_parse.reasons)
                    audit_record = {'movie_id': movie_id, 'source_row': source_row,
                        'raw_company_string': row['production_companies'],
                        'parsed_companies': json.dumps(company_parse.companies, ensure_ascii=False),
                        'parse_status': company_parse.status, 'parse_reason': reason}
                    company_audit.writerow(audit_record)
                    if company_parse.status == 'HEURISTIC':
                        company_heuristic.writerow(audit_record)
                    elif company_parse.status == 'AMBIGUOUS':
                        stats['company_rows_requiring_review'] += 1
                        stats['company_links_excluded_ambiguous'] += len(company_parse.companies)
                        company_review.writerow(audit_record)
                        flags.append(('production_companies', 'company_parsing_review', row['production_companies'], reason))
                nosql.writerow({'movie_id': movie_id, 'title': movie['title'], 'overview': movie['overview'],
                    'genres_raw': row['genres'], 'genres_clean_json': json.dumps(labels['genres'], ensure_ascii=False),
                    'production_companies_raw': row['production_companies'],
                    'production_countries_raw': row['production_countries'],
                    'spoken_languages_raw': row['spoken_languages'], 'keywords': clean_text(row['keywords'])})
                if flags:
                    stats['movies_with_validation_flags'] += 1
                for field, code, raw, details in flags:
                    issues.writerow({'movie_id': movie_id, 'source_row': source_row, 'field': field,
                                     'issue_code': code, 'raw_value': raw, 'details': details})
                    stats['validation_flags'] += 1
                    flag_counts[code] += 1
            LOG.info('Cleaning: %s source records; %s movies retained',
                     f'{chunk[-1][0]:,}', f'{stats["final_movies"]:,}')
    stats.update(write_duplicate_audit(stage/'audit/duplicate_resolution.csv', groups, winners, header))
    return stats, flag_counts, vocabularies


def read_registry(path):
    if not path.exists():
        return {name: {} for name in LOOKUPS}
    registry = json.loads(path.read_text(encoding='utf-8'))
    if set(registry) != set(LOOKUPS):
        raise ValueError('Lookup registry has unexpected groups.')
    for kind, mapping in registry.items():
        if not isinstance(mapping, dict) or any(not isinstance(name, str) or not name or
                type(key) is not int or key <= 0 for name, key in mapping.items()):
            raise ValueError(f'Invalid lookup registry: {kind}')
        if len(set(mapping.values())) != len(mapping):
            raise ValueError(f'Duplicate IDs in lookup registry: {kind}')
    return registry


def write_lookup_files(stage, vocabularies, registry):
    stats = Counter()
    for kind, (id_field, junction) in LOOKUPS.items():
        mapping = registry[kind]
        next_id = max(mapping.values(), default=0) + 1
        for name in sorted(vocabularies[kind] - mapping.keys()):
            mapping[name] = next_id
            next_id += 1
        with ExitStack() as stack:
            lookup = make_writer(stack, stage/f'processed/{kind}.csv', [id_field, 'name'])
            for name in sorted(vocabularies[kind], key=mapping.__getitem__):
                lookup.writerow({id_field: mapping[name], 'name': name})
            link = make_writer(stack, stage/f'processed/{junction}.csv', ['movie_id', id_field])
            f = stack.enter_context((stage/f'{kind}_links.tmp.csv').open(encoding='utf-8', newline=''))
            for row in csv.DictReader(f):
                link.writerow({'movie_id': row['movie_id'], id_field: mapping[row['name']]})
        stats[kind] = len(vocabularies[kind])
        LOG.info('Lookup %s: %s exact-case names', kind, f'{stats[kind]:,}')
    (stage/'audit/lookup_id_registry.json').write_text(
        json.dumps(registry, ensure_ascii=False, sort_keys=True, indent=2)+'\n', encoding='utf-8')
    return stats


def validate_outputs(processed, expected_movies):
    """Read saved CSVs independently; fail before publishing on any broken key."""
    movie_ids = set()
    with (processed/'movies.csv').open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != MOVIE_COLUMNS:
            raise ValueError('Unexpected movies.csv schema.')
        for row in reader:
            mid = int(row['movie_id'])
            if mid in movie_ids or mid <= 0 or not row['title'].strip():
                raise ValueError(f'Duplicate ID/invalid movie: {mid}')
            movie_ids.add(mid)
            if row['adult'] not in ('', 'True', 'False'):
                raise ValueError('Invalid serialized boolean.')
            for field in ['budget', 'revenue', 'runtime']:
                if row[field] and int(row[field]) <= 0:
                    raise ValueError(f'Nonpositive cleaned {field}.')
    if len(movie_ids) != expected_movies:
        raise ValueError('Movie output count does not reconcile.')
    verified = {'movie_id_unique': True, 'movie_count': len(movie_ids)}
    for kind, (id_field, junction) in LOOKUPS.items():
        lookup_ids, names = set(), set()
        with (processed/f'{kind}.csv').open(encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                key = int(row[id_field])
                if key <= 0 or key in lookup_ids or row['name'] in names or not row['name']:
                    raise ValueError(f'Duplicate or invalid lookup: {kind}')
                lookup_ids.add(key)
                names.add(row['name'])
        # Encode pairs into integers to reduce memory; retain exact uniqueness.
        base = max(lookup_ids, default=0) + 1
        pairs = set()
        with (processed/f'{junction}.csv').open(encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                mid, key = int(row['movie_id']), int(row[id_field])
                if mid not in movie_ids or key not in lookup_ids:
                    raise ValueError(f'Orphan reference in {junction}.')
                pair = mid * base + key
                if pair in pairs:
                    raise ValueError(f'Duplicate composite pair in {junction}.')
                pairs.add(pair)
        verified[junction] = {'unique_pairs': len(pairs), 'movie_fk_valid': True, 'lookup_fk_valid': True}
        LOG.info('Validated %s: %s unique links; all references exist', junction, f'{len(pairs):,}')
    nosql_ids = set()
    with (processed/'movie_nosql_source.csv').open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != NOSQL_COLUMNS:
            raise ValueError('Unexpected NoSQL source schema.')
        for row in reader:
            mid = int(row['movie_id'])
            if mid in nosql_ids or mid not in movie_ids:
                raise ValueError('NoSQL source has duplicate/orphan movie ID.')
            json.loads(row['genres_clean_json'])
            nosql_ids.add(mid)
    if nosql_ids != movie_ids:
        raise ValueError('NoSQL source/movie ID sets differ.')
    verified['nosql_matches_movie_ids'] = True
    return verified


def validate_company_audits(stage, stats):
    """Reconcile all company provenance with saved links and status-only audits.

    Files share selected-source order, so a streaming merge can check every
    included/excluded pair without retaining all company links in memory.
    """
    with (stage/'processed/production_companies.csv').open(encoding='utf-8', newline='') as f:
        name_to_id = {r['name']: r['company_id'] for r in csv.DictReader(f)}
    counts, seen = Counter(), set()
    with ExitStack() as stack:
        readers = {name: csv.DictReader(stack.enter_context((stage/path).open(encoding='utf-8', newline='')))
                   for name, path in {
                       'all': 'audit/company_parsing_audit.csv',
                       'AMBIGUOUS': 'audit/company_parsing_review.csv',
                       'HEURISTIC': 'audit/company_parsing_heuristic.csv',
                       'links': 'processed/movie_companies.csv'}.items()}
        for record in readers['all']:
            mid, status = record['movie_id'], record['parse_status']
            if mid in seen or status not in {'SAFE', 'HEURISTIC', 'AMBIGUOUS'}:
                raise ValueError('Duplicate company provenance or invalid classification.')
            seen.add(mid)
            parsed = parse_companies(record['raw_company_string'])
            names = json.loads(record['parsed_companies'])
            if names != parsed.companies or status != parsed.status or record['parse_reason'] != '; '.join(parsed.reasons):
                raise ValueError('Company audit does not reproduce the parser result.')
            counts['company_rows_' + status.lower()] += 1
            if status != 'SAFE' and next(readers[status], None) != record:
                raise ValueError(f'{status} audit is not the correct provenance subset.')
            if status == 'AMBIGUOUS':
                counts['company_links_excluded_ambiguous'] += len(names)
                continue
            for name in names:
                link = next(readers['links'], None)
                if name not in name_to_id or link != {'movie_id': mid, 'company_id': name_to_id[name]}:
                    raise ValueError('Company link missing, ambiguous, or different from provenance.')
                counts['movie_companies'] += 1
        if any(next(readers[name], None) is not None for name in ['AMBIGUOUS', 'HEURISTIC', 'links']):
            raise ValueError('Extra company links or audit records not supported by provenance.')
    for name in ['company_rows_safe', 'company_rows_heuristic', 'company_rows_ambiguous',
                 'company_links_excluded_ambiguous', 'movie_companies']:
        if counts[name] != stats[name]:
            raise ValueError(f'Company classification count mismatch: {name}')
    if counts['company_rows_ambiguous'] != stats['company_rows_requiring_review']:
        raise ValueError('Manual company review must contain AMBIGUOUS rows only.')
    return {'provenance_reproduces_parser': True, 'normalized_links_match_safe_and_heuristic': True,
            'ambiguous_links_excluded': True, 'status_audit_subsets_valid': True,
            'nonempty_company_rows_audited': len(seen)}


def write_summary(stage, stats, flags, verification, source, source_hash, as_of):
    content = [
        '# TMDB ETL preparation summary', '',
        f'Source: `{source.name}`. Review date: **{as_of}**. Source SHA-256 unchanged: `{source_hash}`.', '',
        '## Counts', '', '| Metric | Count |', '| --- | ---: |',
    ]
    for key, value in sorted(stats.items()):
        content.append(f'| {key} | {value:,} |')
    content += ['', 'Duplicate records resolved means extra occurrences beyond one selected row per valid ID. '
        'Rejected movies are selected records with unusable titles, plus any raw records with invalid IDs. '
        'Exact duplicate extras are a subset of resolved duplicates, not an additional subtraction.', '',
        f"Reconciliation: {stats['raw_rows']:,} raw − {stats['duplicate_records_resolved']:,} duplicate extras "
        f"− {stats['rejected_movies']:,} rejected = {stats['final_movies']:,} final movies.", '',
        '## Validation flags', '', '| Issue | Count |', '| --- | ---: |']
    content += [f'| {code} | {count:,} |' for code, count in sorted(flags.items())]
    content += ['', 'Counts are issue rows, not distinct movies. Multiple company reasons share one '
        '`company_parsing_review` flag per movie. Only retained winning movies are scalar-validated; '
        'discarded duplicates remain traceable through duplicate_resolution.csv.', '',
        '## Verification', '', '```json', json.dumps(verification, indent=2), '```', '',
        'All saved movies have unique positive movie_id values; junction pairs are unique; every '
        'junction movie and lookup reference exists; the NoSQL source has exactly the same movie IDs.', '',
        '## Assumptions and unresolved decisions', '',
        '- Completeness: 23 equally weighted fields excluding id; nonempty usable scalar values score 1. '
        'Financial/runtime zeros and invalid scalars score 0. False, zero votes, zero ratings and zero '
        'popularity are valid populated values. Nonempty list fields each score once.',
        '- Choose highest completeness, then vote_count, then popularity, then earliest source data row. '
        'Source order is not a timestamp. Resolve duplicates before rejecting unusable titles.',
        '- Budget/revenue/runtime zeros become analytical nulls. Negative or malformed scalar values '
        'become null and receive flags. Ratings/votes/popularity retain valid zeros.',
        '- Company fields are SAFE (ordinary names/lists), HEURISTIC (documented suffix/enclosure '
        'repairs or exact-label deduplication), or AMBIGUOUS (unresolved boundaries/fragments). '
        'Only SAFE and HEURISTIC labels enter normalized company outputs. Review contains AMBIGUOUS '
        'rows only; all nonempty selected fields have provenance in company_parsing_audit.csv. '
        'HEURISTIC rows also appear in company_parsing_heuristic.csv. Case differences never merge.',
        '- Company status counts cover retained, selected movies with nonempty company fields. '
        'Excluded company links count distinct provisional candidate labels on AMBIGUOUS rows; '
        'they are not a claim about the true number of companies hidden in ambiguous text. '
        'The entire ambiguous row is withheld from the normalized junction. SAFE is confidence '
        'in parsing the observed syntax, not externally verified company identity.',
        '- Country and language entries are labels, not verified ISO identities. Historical names and '
        'semicolon-containing language names are preserved. Original-language codes remain separate.',
        '- Review spam-like titles, extreme values, old/future dates and encoding flags before deciding '
        'on further exclusions. Flagged movies remain in this output.',
        '- Persistent lookup_id_registry.json preserves IDs on later runs. New labels receive new IDs; '
        'no longer used labels remain reserved in the registry but are omitted from active lookup CSVs.',
        '- CSV null is an empty field; downstream readers must disable automatic NA-token inference '
        'and apply explicit types. Raw-preservation columns keep source text; keywords receive outer '
        'whitespace cleanup only.',
        '- No MySQL tables, MongoDB collections, frontend or ML artifacts were created.', '',
        'See README_ETL.md for thresholds, parser limitations, commands and file schemas.', '',
    ]
    (stage/'audit/etl_summary.md').write_text('\n'.join(content), encoding='utf-8')
    manifest = {'source_name': source.name, 'source_sha256': source_hash,
                'as_of': str(as_of), 'statistics': dict(sorted(stats.items())),
                'validation_flag_counts': dict(sorted(flags.items())), 'verification': verification}
    (stage/'audit/etl_summary.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')


def run_pipeline(source, output, chunk_size=25000, as_of=date(2026, 9, 23)):
    if chunk_size <= 0:
        raise ValueError('chunk-size must be positive.')
    source, output = Path(source).resolve(), Path(output).resolve()
    header = read_header(source)
    output.mkdir(parents=True, exist_ok=True)
    for name in ('raw', 'processed', 'audit'):
        (output/name).mkdir(exist_ok=True)
    # Refuse a source path that would be overwritten by any generated CSV.
    reserved = [output/'processed/movies.csv', output/'processed/movie_nosql_source.csv']
    reserved += [output/f'processed/{n}.csv' for n in LOOKUPS]
    reserved += [output/f'processed/{link}.csv' for _, link in LOOKUPS.values()]
    reserved += [output/f'audit/{n}.csv' for n in ['rejected_movies', 'duplicate_resolution',
                                                 'company_parsing_review', 'company_parsing_audit',
                                                 'company_parsing_heuristic', 'validation_issues']]
    if source in [p.resolve() for p in reserved]:
        raise ValueError('Input overlaps a generated output; refusing to overwrite the source.')
    lock = output/'.etl.lock'
    with lock.open('x', encoding='utf-8') as f:
        f.write(str(os.getpid()))
    try:
        before = fingerprint(source)
        registry = read_registry(output/'audit/lookup_id_registry.json')
        winners, raw_count, invalid_ids = select_winners(source, chunk_size)
        LOG.info('Selection finished: %s IDs; %s invalid-ID records', f'{len(winners):,}', invalid_ids)
        with tempfile.TemporaryDirectory(prefix='.etl-stage-', dir=output) as tmp:
            stage = Path(tmp).resolve()
            # TemporaryDirectory only cleans up this verified task-owned subtree.
            if stage.parent != output or not stage.name.startswith('.etl-stage-'):
                raise ValueError('Unsafe staging directory.')
            (stage/'processed').mkdir()
            (stage/'audit').mkdir()
            stats, flags, vocabularies = write_cleaned(source, stage, winners, chunk_size, as_of, header)
            stats['raw_rows'] = raw_count
            stats['distinct_valid_movie_ids'] = len(winners)
            stats['duplicate_ids'] = sum(c.occurrences > 1 for c in winners.values())
            stats['duplicate_records_resolved'] = sum(c.occurrences - 1 for c in winners.values())
            # Serialize zero counts too, including fixtures with no rejected movies.
            for key in ['rejected_movies', 'rejected_invalid_id', 'rejected_missing_title',
                        'validation_flags', 'company_rows_requiring_review', 'final_movies',
                        'movies_with_validation_flags', 'identical_duplicate_extra_rows',
                        'identical_only_duplicate_ids', 'conflicting_duplicate_ids',
                        'company_rows_safe', 'company_rows_heuristic', 'company_rows_ambiguous',
                        'company_links_excluded_ambiguous']:
                stats.setdefault(key, 0)
            stats.update(write_lookup_files(stage, vocabularies, registry))
            del winners, vocabularies
            if raw_count - stats['duplicate_records_resolved'] - stats['rejected_movies'] != stats['final_movies']:
                raise ValueError('Raw-to-clean row reconciliation failed.')
            verification = validate_outputs(stage/'processed', stats['final_movies'])
            for _, junction in LOOKUPS.values():
                stats.setdefault(junction, 0)
                if stats[junction] != verification[junction]['unique_pairs']:
                    raise ValueError(f'Junction count mismatch: {junction}')
            verification['company_parsing'] = validate_company_audits(stage, stats)
            if fingerprint(source) != before:
                raise ValueError('Source changed during processing; staged output will not be published.')
            write_summary(stage, stats, flags, verification, source, before, as_of)
            # Only publish after all validation. Each file replacement is atomic;
            # the collection is not a multi-file transaction (see README recovery).
            for folder in ('processed', 'audit'):
                for path in sorted((stage/folder).iterdir()):
                    path.replace(output/folder/path.name)
            LOG.info('Completed and validated: %s movies', f'{stats["final_movies"]:,}')
            return dict(stats)
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'TMDB_movie_dataset_v11.csv')
    parser.add_argument('--output-dir', type=Path, default=ROOT/'data')
    parser.add_argument('--chunk-size', type=int, default=25000)
    parser.add_argument('--as-of', type=date.fromisoformat, default=date(2026, 9, 23),
                        help='Fixed review date, default 2026-09-23; never uses the moving clock.')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', datefmt='%H:%M:%S')
    csv.field_size_limit(10_000_000)
    stats = run_pipeline(args.input, args.output_dir, args.chunk_size, args.as_of)
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    main()
