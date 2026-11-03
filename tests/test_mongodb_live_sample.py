"""Opt-in five-movie integration check; owns and cleans a unique scratch collection.

Requires a prepared five-movie sample and INF2003_MONGODB_SAMPLE_TEST=1.
Ordinary unittest discovery skips this test. No full import or main collection writes.
"""

import json
import os
import re
import sqlite3
import unittest
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from bson import Int64, json_util
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, OperationFailure
from src.database import load_mongodb as loader


@unittest.skipUnless(os.environ.get('INF2003_MONGODB_SAMPLE_TEST') == '1', 'explicit live sample opt-in required')
class MongoLiveSampleTests(unittest.TestCase):
    def test_five_real_movies_and_namespace_safety(self):
        work = Path(os.environ.get('INF2003_MONGODB_SAMPLE_DIR', loader.ROOT/'data/mongodb/stage3ca-sample'))
        manifest = json.loads((work/'manifest.json').read_text(encoding='utf-8'))
        ids = [27205, 37247, 466282, 524087, 1453660]
        self.assertEqual(manifest['mode'], 'sample')
        self.assertEqual(manifest['document_count'], 5)
        self.assertEqual(manifest['selected_movie_ids'], ids)
        # Existing full-dataset fingerprint baseline: inputs were not rewritten.
        baseline = json.loads((loader.ROOT/'docs/datatype_review.json').read_text())['processed_sha256']
        for filename, digest in baseline.items():
            self.assertEqual(manifest['files'][filename]['sha256'], digest, filename)
        uri = os.environ.get('MONGODB_URI', 'mongodb://127.0.0.1:27017/?directConnection=true')
        database, collection = 'inf2003_scratch_stage3ca', 'movies_sample_' + uuid.uuid4().hex
        with MongoClient(uri, serverSelectionTimeoutMS=5000, tz_aware=True) as client:
            before = set(client[database].list_collection_names())
            self.assertNotIn(collection, before)
            try:
                report = loader.load(work, uri, database, collection, batch_size=2)
                self.assertEqual(report['status'], 'COMPLETE')
                target = client[database][collection]
                docs = {int(d['_id']): d for d in target.find({})}
                self.assertEqual(sorted(docs), ids)
                model = (loader.ROOT/'docs/mongodb_document_model.md').read_text(encoding='utf-8')
                example = re.search(r'```json\n(.*?)\n```', model, re.S).group(1)
                expected = json_util.loads(example, json_options=json_util.JSONOptions(tz_aware=True))
                self.assertEqual(docs[27205], expected)  # independent approved-document oracle
                with sqlite3.connect(f'{(work/"joins.sqlite").resolve().as_uri()}?mode=ro', uri=True) as staging:
                    for identity, doc in docs.items():
                        movie = json.loads(staging.execute('SELECT payload FROM movies WHERE id=?', (identity,)).fetchone()[0])
                        source = json.loads(staging.execute('SELECT payload FROM source WHERE id=?', (identity,)).fetchone()[0])
                        self.assertIsInstance(doc['_id'], Int64)
                        self.assertIs(type(doc['schema_version']), int)
                        for field in loader.TEXT_FIELDS:
                            self.assertEqual(doc[field], movie[field] if movie[field] != '' else None)
                        for field in loader.RAW_FIELDS:
                            self.assertEqual(doc['source'][field], source[field])
                        if source['keywords']:
                            self.assertEqual(doc['keywords']['source_text'], source['keywords'])
                        else:
                            self.assertNotIn('keywords', doc)
                        for field in ('budget', 'revenue'):
                            value = doc['financials'][field]
                            if movie[field] == '':
                                self.assertIsNone(value)
                            else:
                                self.assertIsInstance(value, Int64)
                                self.assertEqual(value, int(movie[field]))
                        self.assertEqual(doc['popularity'].to_decimal(), Decimal(movie['popularity']))
                        self.assertEqual(doc['ratings']['vote_average'].to_decimal(), Decimal(movie['vote_average']))
                        self.assertIs(type(doc['ratings']['vote_count']), int)
                        self.assertEqual(doc['ratings']['vote_count'], int(movie['vote_count']))
                        if movie['release_date']:
                            self.assertEqual(doc['release_date'], datetime.fromisoformat(movie['release_date']).replace(tzinfo=timezone.utc))
                        self.assertEqual(doc['adult'], None if movie['adult'] == '' else movie['adult'] == 'True')
                        for field, key, _, _ in loader.ASSOCIATIONS:
                            self.assertEqual(len(doc[field]), len({v[key] for v in doc[field]}))
                            self.assertTrue(all(type(v[key]) is int for v in doc[field]))
                self.assertEqual(docs[466282]['financials'], {'budget': None, 'revenue': None})
                self.assertEqual(docs[37247]['source']['company_parse']['status'], 'HEURISTIC')
                self.assertEqual({c['name'] for c in docs[37247]['production_companies']},
                                 {'Lawrence Turman Films, Inc.', 'AVCO Embassy Pictures'})
                self.assertEqual(docs[524087]['source']['company_parse']['status'], 'AMBIGUOUS')
                self.assertEqual(docs[524087]['production_companies'], [])
                self.assertEqual(docs[1453660]['popularity'].to_decimal(), Decimal('0.1928571428571428'))
                self.assertEqual(set(target.index_information()), {'_id_'})
                with self.assertRaises(DuplicateKeyError):
                    target.insert_one(docs[27205])
                invalid = dict(docs[27205], _id=999)  # Int32 must be rejected by collection validator.
                with self.assertRaises(OperationFailure) as failure:
                    target.insert_one(invalid)
                self.assertEqual(failure.exception.code, 121)
                with self.assertRaisesRegex(RuntimeError, 'CollectionInvalid'):
                    loader.load(work, uri, database, collection, batch_size=2)
                self.assertEqual(target.count_documents({}), 5)
            finally:
                client[database].drop_collection(collection)
            self.assertEqual(set(client[database].list_collection_names()), before)
            print('Five real movies: BSON, source fidelity, approved Inception document, '
                  'company confidence, uniqueness and existing-namespace guards PASS; scratch cleaned.', flush=True)


if __name__ == '__main__':
    unittest.main()
