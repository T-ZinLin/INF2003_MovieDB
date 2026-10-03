import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.etl.clean_tmdb import run_pipeline, validate_outputs, validate_company_audits
from src.etl.parsers import clean_text, parse_companies, parse_labels
from src.etl.validators import RAW_COLUMNS, clean_scalar, selection_rank


def raw(mid, title='A movie', **fields):
    row = dict.fromkeys(RAW_COLUMNS, '')
    row.update(id=str(mid), title=title, adult='False', vote_count='0', popularity='0',
               vote_average='0', budget='0', revenue='0', runtime='0')
    row.update(fields)
    return row


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class ParserTests(unittest.TestCase):
    def test_literals_and_delimiters(self):
        for value in ['NA', 'na', 'None', 'none', 'Nan', 'null']:
            self.assertEqual(clean_text('  '+value+'  '), value)
        self.assertIsNone(clean_text(' \t '))
        self.assertEqual(parse_labels('Drama, Drama, Action'), ['Drama', 'Action'])
        self.assertEqual(parse_labels('Chichewa; Nyanja, Haitian; Haitian Creole'),
                         ['Chichewa; Nyanja', 'Haitian; Haitian Creole'])

    def test_conservative_companies(self):
        parsed = parse_companies('Lawrence Turman Films, Inc., Company, LLC, company, LLC')
        self.assertEqual(parsed.companies, ['Lawrence Turman Films, Inc.', 'Company, LLC', 'company, LLC'])
        self.assertIn('corporate_suffix_reattached', parsed.reasons)
        self.assertEqual(parsed.status, 'HEURISTIC')
        parsed = parse_companies('Theatre (A, Director; B, Producer), Next')
        self.assertEqual(parsed.companies, ['Theatre (A, Director; B, Producer)', 'Next'])
        self.assertIn('comma_inside_grouped_name', parsed.reasons)
        self.assertEqual(parse_companies('ONF | NFB').companies, ['ONF | NFB'])
        self.assertIn('unbalanced_brackets', parse_companies('One (bad, Two').reasons)
        self.assertEqual(parse_companies('   ').companies, [])
        self.assertIsNone(parse_companies('   ').status)

    def test_requested_company_examples(self):
        cases = [
            ('Legendary Pictures, Syncopy, Warner Bros. Pictures', 'SAFE',
             ['Legendary Pictures', 'Syncopy', 'Warner Bros. Pictures']),
            ('Lawrence Turman Films, Inc., AVCO Embassy Pictures', 'HEURISTIC',
             ['Lawrence Turman Films, Inc.', 'AVCO Embassy Pictures']),
            ('Henson Associates, Inc., Lucasfilm Ltd., The Jim Henson Company', 'HEURISTIC',
             ['Henson Associates, Inc.', 'Lucasfilm Ltd.', 'The Jim Henson Company']),
            ('ONF | NFB', 'SAFE', ['ONF | NFB']),
            ('Company, Ltd.', 'HEURISTIC', ['Company, Ltd.']),
        ]
        for value, status, expected in cases:
            with self.subTest(value=value):
                result = parse_companies(value)
                self.assertEqual((result.status, result.companies), (status, expected))

    def test_company_suffix_variants(self):
        for suffix in ['Inc.', 'Inc', 'Ltd.', 'Ltd', 'LLC', 'L.L.C.', 'Co.',
                       'Corp.', 'Corporation', 'Limited', 'inc.', 'LIMITED']:
            with self.subTest(suffix=suffix):
                result = parse_companies('Company, ' + suffix + ', Other')
                self.assertEqual(result.status, 'HEURISTIC')
                self.assertEqual(result.companies, ['Company, ' + suffix, 'Other'])
        self.assertEqual(parse_companies('Company, Co., Ltd.').status, 'HEURISTIC')

    def test_company_uncertain_boundaries(self):
        for raw_company in ['Company,', 'Company, ', 'Company,, Other', 'Company,Other',
                            'Company (Other, Studio', 'Company], Other', '"Company, Other',
                            'Inc., Other', 'Company, Inc., LLC', 'Company, , Other',
                            'Company, &, Other', 'Company, and, Other']:
            with self.subTest(value=raw_company):
                self.assertEqual(parse_companies(raw_company).status, 'AMBIGUOUS')

    def test_company_enclosures_literal_punctuation_and_case(self):
        for value in ['Company (A,B), Other', 'Company [A, B], Other', '"Company, A", Other']:
            with self.subTest(value=value):
                parsed = parse_companies(value)
                self.assertEqual(parsed.status, 'HEURISTIC')
                self.assertEqual(len(parsed.companies), 2)
        self.assertEqual(parse_companies('Company; Studios | Films').status, 'SAFE')
        self.assertEqual(parse_companies('Company, company').companies, ['Company', 'company'])
        self.assertEqual(parse_companies('Company, Company').companies, ['Company'])
        self.assertEqual(parse_companies('Company, Company').status, 'HEURISTIC')

    def test_scalar_boundaries(self):
        self.assertEqual(clean_scalar('revenue', '4999999999'), (4_999_999_999, None))
        for field in ['budget', 'revenue', 'runtime']:
            self.assertEqual(clean_scalar(field, '0'), (None, None))
            self.assertEqual(clean_scalar(field, '-12'), (None, 'negative_'+field))
        for value in ['0', '10']:
            self.assertEqual(clean_scalar('vote_average', value), (Decimal(value), None))
        self.assertEqual(clean_scalar('vote_average', '10.01')[1], 'vote_average_out_of_range')
        self.assertEqual(clean_scalar('popularity', '2994.357'), (Decimal('2994.357'), None))
        self.assertEqual(clean_scalar('popularity', 'NaN')[1], 'invalid_numeric')
        self.assertEqual(clean_scalar('adult', 'False'), (False, None))
        self.assertEqual(clean_scalar('adult', 'false'), (None, 'invalid_boolean'))
        self.assertEqual(clean_scalar('release_date', '1800-01-01'), (date(1800, 1, 1), None))
        self.assertEqual(clean_scalar('release_date', '2025-02-29')[1], 'invalid_release_date')

    def test_completeness_does_not_reward_unknown_zero(self):
        self.assertEqual(selection_rank(raw(1)), selection_rank(raw(1, budget='', runtime='', revenue='')))
        self.assertGreater(selection_rank(raw(1, overview='Useful')), selection_rank(raw(1, vote_count='99999')))


class PipelineTests(unittest.TestCase):
    def test_company_classification_provenance_and_exclusion(self):
        with tempfile.TemporaryDirectory(prefix='tmdb-company-tests-') as directory:
            root = Path(directory)
            source, out = root/'raw.csv', root/'data'
            rows = [raw(1, production_companies='Legendary Pictures, Syncopy, Warner Bros. Pictures'),
                    raw(2, production_companies='  Company, Ltd.  '),
                    raw(3, production_companies='Broken,Name, Other'),
                    raw(4, production_companies='ONF | NFB'),
                    raw(5, production_companies='Inc., Elsewhere'),
                    raw(6, production_companies='  '),
                    raw(7, production_companies='Case, case')]
            with source.open('w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=RAW_COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            stats = run_pipeline(source, out, chunk_size=2)
            self.assertEqual(stats['company_rows_safe'], 3)
            self.assertEqual(stats['company_rows_heuristic'], 1)
            self.assertEqual(stats['company_rows_ambiguous'], 2)
            self.assertEqual(stats['company_rows_requiring_review'], 2)
            self.assertEqual(stats['company_links_excluded_ambiguous'], 4)
            audit = read_csv(out/'audit/company_parsing_audit.csv')
            self.assertEqual(len(audit), 6)
            self.assertEqual(audit[1]['raw_company_string'], '  Company, Ltd.  ')
            self.assertEqual({r['parse_status'] for r in read_csv(out/'audit/company_parsing_review.csv')}, {'AMBIGUOUS'})
            self.assertEqual({r['parse_status'] for r in read_csv(out/'audit/company_parsing_heuristic.csv')}, {'HEURISTIC'})
            links = read_csv(out/'processed/movie_companies.csv')
            self.assertEqual(len(links), 7)
            self.assertTrue(all(r['movie_id'] not in {'3', '5', '6'} for r in links))
            names = {r['name'] for r in read_csv(out/'processed/production_companies.csv')}
            self.assertTrue({'Case', 'case'} <= names)
            self.assertTrue(names.isdisjoint({'Inc.', 'Broken,Name', 'Other', 'Elsewhere'}))
            self.assertEqual(len(read_csv(out/'processed/movies.csv')), 7)
            nosql = {r['movie_id']: r for r in read_csv(out/'processed/movie_nosql_source.csv')}
            self.assertEqual(nosql['3']['production_companies_raw'], 'Broken,Name, Other')
            # A company-audit status leak is independently detected after save.
            with (out/'audit/company_parsing_review.csv').open('a', encoding='utf-8', newline='') as f:
                csv.DictWriter(f, fieldnames=list(audit[0])).writerow(audit[0])
            with self.assertRaisesRegex(ValueError, 'Extra company links or audit records'):
                validate_company_audits(out, stats)

    def test_full_pipeline_determinism_and_integrity(self):
        with tempfile.TemporaryDirectory(prefix='tmdb-tests-') as directory:
            root = Path(directory).resolve()
            source, out = root/'raw.csv', root/'data'
            rows = [
                raw(1, overview='complete', vote_count='1'),
                raw(1, vote_count='999'),  # completeness wins over votes
                raw(2, overview='v', vote_count='1'),
                raw(2, overview='v', vote_count='2'),
                raw(3, popularity='1'), raw(3, popularity='2'),
                raw(4, 'earlier'), raw(4, 'later'),
                raw(5, 'identical'), raw(5, 'identical'),
                raw(6, '  '),
                raw(7, ' Clean ', revenue='-12', runtime='-28', budget='0',
                    original_language='na', overview=' None ', adult='unexpected',
                    release_date='2099-12-31', genres='Drama, Drama, Action',
                    production_companies='  Example, Inc., Other  ',
                    production_countries='Burma, Myanmar, Burma',
                    spoken_languages='Chichewa; Nyanja, Haitian; Haitian Creole',
                    keywords='  paris, france; none  '),
                raw(8, runtime='14400', revenue='4999999999', release_date='1800-01-01'),
                raw('bad', 'Invalid ID'),
                raw(9, 'customer service phone number'),
            ]
            with source.open('w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=RAW_COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            original = source.read_bytes()
            stats = run_pipeline(source, out, chunk_size=3)
            self.assertEqual(stats['raw_rows'], 15)
            self.assertEqual(stats['duplicate_records_resolved'], 5)
            self.assertEqual(stats['rejected_movies'], 2)
            self.assertEqual(stats['final_movies'], 8)
            movies = {r['movie_id']: r for r in read_csv(out/'processed/movies.csv')}
            self.assertEqual(movies['1']['vote_count'], '1')
            self.assertEqual(movies['2']['vote_count'], '2')
            self.assertEqual(movies['3']['popularity'], '2')
            self.assertEqual(movies['4']['title'], 'earlier')
            self.assertNotIn('6', movies)
            self.assertEqual(movies['7']['overview'], 'None')
            self.assertEqual(movies['7']['original_language'], 'na')
            self.assertEqual(movies['7']['revenue'], '')
            self.assertEqual(movies['7']['adult'], '')
            self.assertEqual(movies['8']['runtime'], '14400')
            self.assertEqual(movies['8']['revenue'], '4999999999')
            self.assertIn('9', movies)  # suspicious title is retained
            nosql = {r['movie_id']: r for r in read_csv(out/'processed/movie_nosql_source.csv')}
            self.assertEqual(nosql['7']['keywords'], 'paris, france; none')
            self.assertEqual(nosql['7']['production_companies_raw'], '  Example, Inc., Other  ')
            reasons = {r['movie_id']: r['selection_reason'] for r in read_csv(out/'audit/duplicate_resolution.csv')}
            self.assertEqual(reasons['1'], 'highest_completeness')
            self.assertEqual(reasons['2'], 'highest_vote_count')
            self.assertEqual(reasons['3'], 'highest_popularity')
            self.assertEqual(reasons['5'], 'identical_rows_keep_earliest')
            saved = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for folder in ['processed', 'audit'] for p in (out/folder).iterdir()}
            self.assertEqual(run_pipeline(source, out, chunk_size=7), stats)
            after = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for folder in ['processed', 'audit'] for p in (out/folder).iterdir()}
            self.assertEqual(saved, after)
            self.assertEqual(source.read_bytes(), original)

            # A new interpreter has a different set/hash order. Outputs must not.
            for seed in ['7', '99']:
                env = dict(os.environ, PYTHONHASHSEED=seed)
                subprocess.run([sys.executable, '-m', 'src.etl.clean_tmdb', '--input', str(source),
                                '--output-dir', str(out), '--chunk-size', '4'],
                               env=env, capture_output=True, text=True, check=True)
                self.assertEqual(saved, {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                                 for folder in ['processed', 'audit'] for p in (out/folder).iterdir()})

            # Persistent IDs survive a new label that sorts before old labels.
            registry_before = json.loads((out/'audit/lookup_id_registry.json').read_text())
            with source.open('a', encoding='utf-8', newline='') as f:
                csv.DictWriter(f, fieldnames=RAW_COLUMNS).writerow(raw(10, genres='AAA, Drama'))
            run_pipeline(source, out, chunk_size=2)
            registry_after = json.loads((out/'audit/lookup_id_registry.json').read_text())
            for kind, mapping in registry_before.items():
                for name, key in mapping.items():
                    self.assertEqual(registry_after[kind][name], key)
            self.assertGreater(registry_after['genres']['AAA'], max(registry_before['genres'].values()))

            # Validation independently detects damaged saved junction files.
            links = out/'processed/movie_genres.csv'
            with links.open('a', encoding='utf-8', newline='') as f:
                csv.writer(f).writerow([999999, 1])
            with self.assertRaisesRegex(ValueError, 'Orphan reference'):
                validate_outputs(out/'processed', 9)


if __name__ == '__main__':
    unittest.main()
