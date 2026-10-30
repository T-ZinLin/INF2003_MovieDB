"""Static relational-contract checks, not a substitute for MySQL execution.

The extractor intentionally accepts the simple CREATE TABLE layout used here.
It is not advertised as a general SQL parser or server syntax validator.
"""

import csv
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DDL = re.sub(r'--[^\n]*', '', (ROOT/'sql/schema.sql').read_text(encoding='utf-8'))
TABLES = {name: (body, options) for name, body, options in re.findall(
    r'CREATE TABLE `([^`]+)`\s*\((.*?)\)\s*(ENGINE=.*?);', DDL, re.S)}


def columns(body):
    return {name: definition.strip() for name, definition in
            re.findall(r'^\s*`([^`]+)`\s+(.+?)(?:,)?$', body, re.M)}


def primary_key(body):
    return tuple(re.findall(r'`([^`]+)`', re.search(r'PRIMARY KEY\s*\(([^)]+)\)', body)[1]))


class SchemaContractTests(unittest.TestCase):
    def test_retained_rating_index_matches_live_definition(self):
        self.assertRegex(TABLES['Movie'][0],
                         r'KEY `idx_movie_rating_votes_id` \(`vote_average` DESC, `vote_count` DESC, `movie_id` ASC\)')
        self.assertEqual(len(re.findall(r'\bPRIMARY KEY\b|\bKEY\s+`', DDL)), 25)

    def test_numeric_types_preserve_reviewed_cleaned_values(self):
        from src.database.prepare_import import decimal_fits, DECIMALS
        movie = columns(TABLES['Movie'][0])
        review = json.loads((ROOT/'docs/datatype_review.json').read_text(encoding='utf-8'))
        for name, (precision, scale) in DECIMALS.items():
            self.assertIn(f'DECIMAL({precision},{scale})', movie[name])
            observed = review['numeric'][name]
            self.assertLessEqual(observed['integer_digits'], precision - scale)
            self.assertLessEqual(observed['fraction_digits'], scale)
            self.assertTrue(decimal_fits(observed['max'], precision, scale))
        self.assertTrue(decimal_fits('0.1928571428571428', 20, 16))
        for name in ('budget', 'revenue', 'runtime', 'vote_count'):
            self.assertIn('BIGINT UNSIGNED' if name in ('budget', 'revenue') else 'INT UNSIGNED', movie[name])
            observed = review['numeric'][name]
            self.assertEqual(observed['fraction_digits'], 0)
            self.assertGreaterEqual(int(observed['min']), 0)
            self.assertLessEqual(int(observed['max']), 2**(64 if name in ('budget', 'revenue') else 32)-1)

    def test_tables_match_existing_csv_contracts(self):
        mapping = {'Movie': 'movies', 'Genre': 'genres', 'Movie_Genre': 'movie_genres',
                   'Production_Company': 'production_companies', 'Movie_Company': 'movie_companies',
                   'Country': 'countries', 'Movie_Country': 'movie_countries',
                   'Language': 'languages', 'Movie_Language': 'movie_languages'}
        self.assertEqual(set(TABLES), set(mapping))
        for table, csv_name in mapping.items():
            with self.subTest(table=table):
                body, options = TABLES[table]
                self.assertIn('ENGINE=InnoDB', options)
                self.assertIn('CHARACTER SET utf8mb4', options)
                csv_path = ROOT/f'data/processed/{csv_name}.csv'
                if csv_path.exists():
                    with csv_path.open(encoding='utf-8', newline='') as f:
                        self.assertEqual(list(columns(body)), next(csv.reader(f)))
        self.assertEqual(set(columns(TABLES['Language'][0])), {'language_id', 'name'})

    def test_foreign_keys_have_matching_types_parent_keys_and_indexes(self):
        edges = []
        for table, (body, _) in TABLES.items():
            local_columns = columns(body)
            indexes = [primary_key(body)] + [tuple(re.findall(r'`([^`]+)`', key))
                for key in re.findall(r'KEY\s+`[^`]+`\s*\(([^)]+)\)', body)]
            for local, parent, remote in re.findall(
                    r'FOREIGN KEY\s*\(`([^`]+)`\) REFERENCES `([^`]+)`\s*\(`([^`]+)`\)', body):
                edges.append((table, local, parent, remote))
                self.assertIn(parent, TABLES)
                parent_body = TABLES[parent][0]
                local_type = re.match(r'(BIGINT|INT) UNSIGNED', local_columns[local])[0]
                parent_type = re.match(r'(BIGINT|INT) UNSIGNED', columns(parent_body)[remote])[0]
                self.assertEqual(local_type, parent_type)
                self.assertEqual(primary_key(parent_body), (remote,))
                self.assertTrue(any(index[0] == local for index in indexes))
                self.assertIn('NOT NULL', local_columns[local])
        self.assertEqual(len(edges), 8)
        self.assertEqual(DDL.count('ON DELETE RESTRICT ON UPDATE RESTRICT'), len(edges))

    def test_lookup_identity_and_no_redundant_junction_indexes(self):
        for table in ['Genre', 'Production_Company', 'Country', 'Language']:
            body = TABLES[table][0]
            self.assertIn('COLLATE utf8mb4_bin NOT NULL', columns(body)['name'])
            self.assertRegex(body, r'UNIQUE KEY `[^`]+` \(`name`\)')
        for table in ['Movie_Genre', 'Movie_Company', 'Movie_Country', 'Movie_Language']:
            body = TABLES[table][0]
            pk = primary_key(body)
            self.assertEqual(pk[0], 'movie_id')
            self.assertEqual(len(pk), 2)
            indexes = [tuple(re.findall(r'`([^`]+)`', key))
                       for key in re.findall(r'(?<!UNIQUE )KEY\s+`[^`]+`\s*\(([^)]+)\)', body)]
            self.assertEqual(indexes, [tuple(reversed(pk))])

    def test_nullable_unknowns_case_limits_and_ddl_only(self):
        movie = columns(TABLES['Movie'][0])
        for name in ['release_date', 'runtime', 'budget', 'revenue', 'adult', 'popularity',
                     'vote_average', 'vote_count']:
            self.assertNotIn('NOT NULL', movie[name])
            self.assertIn('NULL', movie[name])
        self.assertIn('BIGINT UNSIGNED', movie['revenue'])
        self.assertIn('VARCHAR(500) NOT NULL', movie['title'])
        self.assertNotRegex(DDL, r'\b(?:DROP|TRUNCATE|INSERT|REPLACE|UPDATE|LOAD DATA|AUTO_INCREMENT|CREATE DATABASE)\b(?! RESTRICT)')
        self.assertNotRegex(DDL, r'\b(?:Keyword|Movie_Keyword|release_year|profit|ROI)\b')
        self.assertNotRegex(DDL, r'CHECK\s*\([^;]*(?:CURRENT_DATE|NOW\(|CURDATE\()')
        self.assertIn('`vote_average` BETWEEN 0 AND 10', DDL)
        self.assertIn('`adult` IN (0, 1)', DDL)


if __name__ == '__main__':
    unittest.main()
