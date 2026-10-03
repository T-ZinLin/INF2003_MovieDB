"""Transport/contract regression checks; these do not execute a database."""

import csv
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.database.prepare_import import (ROOT, TABLES, MOVIE_COLUMNS, convert_file,
                                        decimal_fits, encode_field, prepare,
                                        sha256, validate_value)
from src.database import run_sql


def decode_transport(field):
    """Independent reference for the documented LOAD DATA escape subset."""
    if field == r'\N':
        return None
    escapes = {'0': '\0', 'b': '\b', 't': '\t', 'n': '\n', 'r': '\r', 'Z': '\x1a', '\\': '\\'}
    return re.sub(r'\\(.)', lambda match: escapes[match[1]], field)


class ImportTests(unittest.TestCase):
    def test_exact_decimal_boundaries_no_rounding(self):
        for raw in ('0', '2994.357', '0.1928571428571428', '9999.9999999999999999', '1E-16', '1.00000000000000000'):
            self.assertTrue(decimal_fits(raw, 20, 16), raw)
        for raw in ('10000', '0.00000000000000001', 'NaN', 'Infinity', 'bad'):
            self.assertFalse(decimal_fits(raw, 20, 16), raw)
        self.assertFalse(decimal_fits('0.1928571428571428', 18, 6))
        self.assertTrue(decimal_fits('10.000', 5, 3))
        self.assertFalse(decimal_fits('9.9999', 5, 3))

    def test_null_like_text_and_control_characters_round_trip(self):
        values = ['', 'NULL', 'null', 'None', 'NA', r'\N', r'\n', r'C:\new\test',
                  'quote " and comma,', 'tab\tline\nCR\rNUL\0back\bEOF\x1a',
                  'é 中文 🎬', 'Studio', 'studio', 'ONF | NFB; Films']
        for value in values:
            encoded = encode_field(value)
            self.assertNotRegex(encoded, '[\t\r\n\x00\x1a]')
            self.assertEqual(decode_transport(encoded), value if value else None)

    def test_csv_quoting_multiline_and_typed_conversion(self):
        with tempfile.TemporaryDirectory() as td:
            source, target = Path(td)/'movies.csv', Path(td)/'movies.tsv'
            row = dict.fromkeys(MOVIE_COLUMNS, '')
            row.update(movie_id='1', title='A "quoted", title\nnext line',
                       overview='NULL', adult='False', release_date='2026-12-31',
                       popularity='0.1928571428571428', vote_average='8.364',
                       revenue='4999999999', homepage=r'https://x/\N')
            with source.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, MOVIE_COLUMNS, lineterminator='\n')
                writer.writeheader(); writer.writerow(row)
            before = sha256(source)
            self.assertEqual(convert_file(source, target, MOVIE_COLUMNS), 1)
            self.assertEqual(sha256(source), before)
            lines = target.read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(lines), 2)
            actual = dict(zip(MOVIE_COLUMNS, map(decode_transport, lines[1].split('\t'))))
            expected = {col: value or None for col, value in row.items()}
            expected['adult'] = '0'
            self.assertEqual(actual, expected)

    def test_invalid_scalars_fail_before_loading(self):
        for col, value in [('runtime','4294967296'), ('revenue','18446744073709551616'),
                           ('budget','1.2'), ('budget','-1'), ('movie_id','0'),
                           ('movie_id',''), ('title',''), ('adult','unknown'),
                           ('release_date','2026-02-30'), ('release_date','0999-01-01'),
                           ('popularity','0.00000000000000001'), ('vote_average','10.001')]:
            with self.subTest(col=col, value=value), self.assertRaises(ValueError):
                validate_value(col, value)
        self.assertEqual(validate_value('adult', 'True'), '1')
        self.assertEqual(validate_value('adult', ''), '')
        self.assertEqual(validate_value('runtime','4294967295'), '4294967295')
        self.assertEqual(validate_value('revenue','18446744073709551615'), '18446744073709551615')

    def test_malformed_csv_contracts_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            source, target = Path(td)/'in.csv', Path(td)/'out.tsv'
            source.write_text('name,genre_id\na,1\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'header'):
                convert_file(source, target, ('genre_id','name'))
            source.write_text('genre_id,name\n1,a,extra\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'column count'):
                convert_file(source, Path(td)/'out2.tsv', ('genre_id','name'))

    def test_prepare_manifest_preservation_and_changed_transport(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); source = root/'data/processed'; source.mkdir(parents=True)
            output = root/'data/import'
            for _, stem, columns in TABLES:
                values = ['1' if col.endswith('_id') and col != 'imdb_id' else
                          'Example' if col in ('title', 'name') else '' for col in columns]
                with (source/f'{stem}.csv').open('w', encoding='utf-8', newline='') as stream:
                    writer = csv.writer(stream); writer.writerow(columns); writer.writerow(values)
            manifest = prepare(source, output)
            (root/'docs').mkdir()
            review = {'counts': {stem: 1 for _,stem,_ in TABLES},
                      'processed_sha256': {stem+'.csv': record['source_sha256']
                                           for stem,record in manifest['files'].items()}}
            (root/'docs/datatype_review.json').write_text(json.dumps(review), encoding='utf-8')
            with patch.object(run_sql, 'ROOT', root):
                run_sql.verify_transport()
                with (output/'genres.tsv').open('a', encoding='utf-8') as stream:
                    stream.write('2\tChanged\n')
                with self.assertRaisesRegex(ValueError, 'transport file changed'):
                    run_sql.verify_transport()
            with self.assertRaises(FileExistsError):
                prepare(source, output)
            with self.assertRaises(ValueError):
                prepare(source, source/'import')

    def test_sql_load_order_columns_counts_and_guards(self):
        sql = (ROOT/'sql/import_data.sql').read_text(encoding='utf-8')
        loads = re.findall(r"LOAD DATA LOCAL INFILE '([^']+)'\s+INTO TABLE `([^`]+)`(.*?);", sql, re.S)
        self.assertEqual([load[1] for load in loads], [table for table,_,_ in TABLES])
        counts = json.loads((ROOT/'docs/datatype_review.json').read_text(encoding='utf-8'))['counts']
        for (path, table, body), (_, stem, columns) in zip(loads, TABLES):
            self.assertEqual(path, f'data/import/{stem}.tsv')
            self.assertEqual(re.findall(r'`([^`]+)`', body), list(columns))
            self.assertIn('IGNORE 1 LINES', body)
            self.assertIn('CHARACTER SET utf8mb4', body)
            self.assertIn(r"FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'", body)
            self.assertIn(f'@loaded_rows <> {counts[stem]}', sql)
        self.assertEqual(sql.count('GET DIAGNOSTICS'), 9)
        self.assertEqual(sql.count('@load_conditions <> 0'), 9)
        self.assertNotRegex(sql, r'(?:foreign_key_checks|unique_checks)\s*=\s*0')
        self.assertLess(sql.index('START TRANSACTION;'), sql.index('LOAD DATA LOCAL'))
        self.assertGreater(sql.index('COMMIT;'), sql.rindex('LOAD DATA LOCAL'))

    def test_runner_stops_on_error_and_expands_schema_without_execution(self):
        command = run_sql.client_command('import', 'mariadb', '127.0.0.1', 3306, 'user')
        for flag in ('--no-defaults','--skip-force','--skip-reconnect','--binary-mode=1','--local-infile=1'):
            self.assertIn(flag, command)
        expanded = run_sql.sql_text('create')
        self.assertEqual(expanded.count('CREATE TABLE `'), 9)
        self.assertNotRegex(expanded, r'(?m)^SOURCE ')
        self.assertIn('DECIMAL(20,16)', expanded)


if __name__ == '__main__':
    unittest.main()
