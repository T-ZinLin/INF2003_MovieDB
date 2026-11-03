"""Small offline fixtures: no live databases or project CSV writes."""

import csv
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

from bson import Int64
from pymongo.errors import ConnectionFailure
from src.database import load_mongodb as loader


class MongoLoaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs = self.root / 'processed'
        self.inputs.mkdir()
        self.audit = self.root / 'audit' / 'company_parsing_audit.csv'
        self.audit.parent.mkdir()
        self.rows = {}
        movies = []
        for i in (1, 2):
            movie = dict.fromkeys(loader.MOVIE_COLUMNS, '')
            movie.update(movie_id=str(i), title=f'Movie {i}', overview='NA\nNone\r\nnull',
                         original_language='en', adult='False', release_date='0001-01-01',
                         vote_count='0', vote_average='0', popularity='0.1928571428571428')
            if i == 1:
                movie.update(budget='1', revenue='4999999999', runtime='1')
            movies.append(movie)
        self.rows['movies'] = (loader.MOVIE_COLUMNS, movies)
        sources = []
        for movie in reversed(movies):
            source = dict.fromkeys(loader.NOSQL_COLUMNS, '')
            source.update({key: movie[key] for key in ('movie_id', 'title', 'overview')})
            source.update(genres_raw='Drama, Action' if movie['movie_id'] == '1' else '',
                          genres_clean_json='["Drama", "Action"]' if movie['movie_id'] == '1' else '[]',
                          production_companies_raw='  Studio, Inc.  ' if movie['movie_id'] == '1' else 'Unknown,',
                          keywords='NA, None, null')
            sources.append(source)
        self.rows['movie_nosql_source'] = (loader.NOSQL_COLUMNS, sources)
        for _, key, lookup, junction in loader.ASSOCIATIONS:
            self.rows[lookup] = ((key, 'name'), [])
            self.rows[junction] = (('movie_id', key), [])
        self.rows['genres'][1].extend([{'genre_id': '2', 'name': 'Drama'}, {'genre_id': '1', 'name': 'Action'}])
        self.rows['movie_genres'][1].extend([{'movie_id': '1', 'genre_id': '2'}, {'movie_id': '1', 'genre_id': '1'}])
        self.rows['production_companies'][1].append({'company_id': '7', 'name': 'Studio, Inc.'})
        self.rows['movie_companies'][1].append({'movie_id': '1', 'company_id': '7'})
        self.audits = [
            dict(zip(loader.AUDIT_COLUMNS, ['2', '8', 'Unknown,', '["Unknown"]', 'AMBIGUOUS', 'trailing_delimiter'])),
            dict(zip(loader.AUDIT_COLUMNS, ['1', '9', '  Studio, Inc.  ', '["Studio, Inc."]', 'HEURISTIC', 'corporate_suffix_reattached']))]
        self.write_inputs()

    def write_inputs(self):
        for stem, (columns, rows) in self.rows.items():
            self.write_csv(self.inputs / (stem + '.csv'), columns, rows)
        self.write_csv(self.audit, loader.AUDIT_COLUMNS, self.audits)

    @staticmethod
    def write_csv(path, columns, rows):
        with path.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, columns)
            writer.writeheader()
            writer.writerows(rows)

    def prepare(self, name='work', **kwargs):
        return loader.prepare(self.inputs, self.audit, self.root / name,
                              progress=lambda _: None, **kwargs)

    def test_shuffled_key_joins_types_nulls_and_literal_text(self):
        before = {p: loader.sha256(p) for p in self.inputs.glob('*.csv')}
        result = self.prepare()
        docs = [doc for batch in loader.document_batches(self.root/'work/documents.bson', 1) for doc in batch]
        self.assertEqual(result['document_count'], 2)
        one, two = docs
        self.assertIsInstance(one['_id'], Int64)
        self.assertIsInstance(one['financials']['revenue'], Int64)
        self.assertEqual(one['financials']['revenue'], 4999999999)
        self.assertEqual(one['popularity'].to_decimal(), Decimal('0.1928571428571428'))
        self.assertEqual(one['overview'], 'NA\nNone\r\nnull')
        self.assertEqual(one['keywords']['source_text'], 'NA, None, null')
        self.assertEqual(one['release_date'].year, 1)
        self.assertEqual(one['release_date'].utcoffset().total_seconds(), 0)
        self.assertEqual(one['genres'], [{'genre_id': 1, 'name': 'Action'}, {'genre_id': 2, 'name': 'Drama'}])
        self.assertEqual(one['source']['production_companies_raw'], '  Studio, Inc.  ')
        self.assertEqual(one['source']['company_parse']['status'], 'HEURISTIC')
        self.assertEqual(two['source']['company_parse']['status'], 'AMBIGUOUS')
        self.assertEqual(two['production_companies'], [])
        self.assertEqual(two['financials'], {'budget': None, 'revenue': None})
        self.assertFalse(two['adult'])
        self.assertEqual(two['ratings']['vote_count'], 0)
        self.assertEqual(before, {p: loader.sha256(p) for p in before})

    def test_duplicate_and_orphan_keys_rejected(self):
        variants = [('movies', {'movie_id': '1'}, 'UNIQUE'),
                    ('movie_nosql_source', {'movie_id': '1'}, 'UNIQUE'),
                    ('movie_genres', {'movie_id': '1', 'genre_id': '2'}, 'UNIQUE'),
                    ('movie_genres', {'movie_id': '1', 'genre_id': '99'}, 'FOREIGN KEY')]
        for index, (stem, changes, error) in enumerate(variants):
            row = dict(self.rows[stem][1][0], **changes)
            self.rows[stem][1].append(row)
            self.write_inputs()
            with self.assertRaisesRegex(ValueError, error):
                self.prepare(f'failure{index}')
            self.rows[stem][1].pop()
        self.write_inputs()

    def test_missing_source_and_ambiguous_links_rejected(self):
        removed = self.rows['movie_nosql_source'][1].pop()
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, 'missing NoSQL source'):
            self.prepare('missing')
        self.rows['movie_nosql_source'][1].append(removed)
        self.rows['movie_companies'][1].append({'movie_id': '2', 'company_id': '7'})
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, 'AMBIGUOUS.*forbidden'):
            self.prepare('ambiguous')
        self.assertEqual(json.loads((self.root/'ambiguous/manifest.json').read_text())['status'], 'FAILED')

    def test_conversion_errors_are_not_cleaned_or_rounded(self):
        for value in ('NaN', 'Infinity', '-1', '0.12345678901234567890123456789012345'):
            with self.assertRaises(ValueError):
                loader.decimal128(value, 'popularity')
        for field, value, bits, minimum in [('budget', '0', 64, 1), ('runtime', str(2**31), 32, 1),
                                             ('movie_id', str(2**63), 64, 1)]:
            with self.assertRaises(ValueError):
                loader.integer(value, field, bits, minimum, False)
        self.rows['movies'][1][0]['adult'] = 'false'
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, 'adult:'):
            self.prepare('invalid')

    def test_sample_selection_and_optional_omission(self):
        self.rows['movie_nosql_source'][1][0]['keywords'] = ''  # movie 2
        self.rows['movie_nosql_source'][1][0]['production_companies_raw'] = '   '
        self.audits.pop(0)
        self.write_inputs()
        self.prepare(ids=[2])
        doc = next(loader.document_batches(self.root/'work/documents.bson', 1))[0]
        self.assertEqual(doc['_id'], 2)
        self.assertNotIn('keywords', doc)
        self.assertNotIn('company_parse', doc['source'])
        self.assertEqual(doc['source']['production_companies_raw'], '   ')
        with self.assertRaisesRegex(ValueError, 'missing requested'):
            self.prepare('notfound', ids=[999])
        with self.assertRaises(FileExistsError):
            self.prepare()

    def test_full_flag_target_and_artifact_guards_precede_connection(self):
        self.prepare('full', full=True, expected_count=2)  # only two synthetic records
        with patch.object(loader, 'MongoClient') as client:
            with self.assertRaisesRegex(ValueError, 'requires --allow-full'):
                loader.load(self.root/'full', 'unused', 'movie_industry_db', 'movies_stage_test')
            self.prepare()
            with self.assertRaisesRegex(ValueError, 'main movies'):
                loader.load(self.root/'work', 'unused', 'inf2003_scratch', 'movies')
            with (self.root/'work/documents.bson').open('ab') as stream:
                stream.write(b'corruption')
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                loader.load(self.root/'work', 'unused', 'inf2003_scratch', 'movies_sample_test')
            client.assert_not_called()

    def test_failed_batch_stops_without_retry_and_records_uncertainty(self):
        self.prepare()
        client = MagicMock()
        client.__enter__.return_value = client
        target = client.__getitem__.return_value.create_collection.return_value
        target.insert_many.side_effect = [None, ConnectionFailure('may contain sensitive details')]
        with patch.object(loader, 'MongoClient', return_value=client):
            with self.assertRaisesRegex(RuntimeError, 'ConnectionFailure'):
                loader.load(self.root/'work', 'secret-uri', 'inf2003_scratch', 'movies_sample_failure',
                            batch_size=1, progress=lambda _: None)
        self.assertEqual(target.insert_many.call_count, 2)
        target.drop.assert_not_called()
        target.count_documents.assert_not_called()
        report_path = next((self.root/'work').glob('load_*.json'))
        report = json.loads(report_path.read_text())
        self.assertEqual(report['status'], 'FAILED')
        self.assertEqual(report['acknowledged_documents'], 1)
        self.assertEqual(report['pending_batch'], {'first_id': 2, 'last_id': 2, 'size': 1})
        self.assertNotIn('secret-uri', report_path.read_text())


if __name__ == '__main__':
    unittest.main()
