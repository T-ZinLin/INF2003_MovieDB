"""Offline safety/CLI checks for Stage 1B; no database is contacted."""

import subprocess
import unittest
from unittest.mock import patch

from src.database.verify_live_schema import Client, expected_schema, index_parts, literal, normalized_check


class LiveSchemaRunnerTests(unittest.TestCase):
    def test_index_key_directions_include_implicit_ascending(self):
        self.assertEqual(index_parts('`vote_average` DESC, `vote_count` DESC, `movie_id` ASC'),
                         [('vote_average', 'D'), ('vote_count', 'D'), ('movie_id', 'A')])
        self.assertEqual(index_parts('`movie_id`, `genre_id`'),
                         [('movie_id', 'A'), ('genre_id', 'A')])

    def test_authentication_failure_does_not_expose_stderr(self):
        result = subprocess.CompletedProcess([], 1, b'', b"ERROR 1045: private-account authentication details")
        with patch('src.database.verify_live_schema.subprocess.run', return_value=result):
            with self.assertRaises(RuntimeError) as failure:
                Client('mysql', 'test-login').run('SELECT VERSION();')
        self.assertIn('1045', str(failure.exception))
        self.assertNotIn('private-account', str(failure.exception))

    def test_expected_sql_error_requires_failure_and_exact_code(self):
        client = Client('mysql', 'test-login')
        failure = subprocess.CompletedProcess([], 1, b'', b'ERROR 3819 (HY000): test CHECK')
        success = subprocess.CompletedProcess([], 0, b'', b'')
        with patch('src.database.verify_live_schema.subprocess.run', return_value=failure):
            client.run('START TRANSACTION;', database=True, expected_error=3819)
            with self.assertRaises(RuntimeError):
                client.run('START TRANSACTION;', expected_error=1452)
        with patch('src.database.verify_live_schema.subprocess.run', return_value=success):
            with self.assertRaises(RuntimeError):
                client.run('START TRANSACTION;', expected_error=3819)

    def test_local_client_uses_login_path_without_password_or_local_loading(self):
        client = Client('mysql', 'test-login')
        for flag in ('--login-path=test-login', '--host=127.0.0.1', '--port=3306',
                     '--local-infile=0', '--skip-force', '--skip-reconnect'):
            self.assertIn(flag, client.command)
        self.assertFalse(any(arg.startswith('--password') for arg in client.command))

    def test_unicode_literal_and_existing_contract(self):
        text = "Caf\u00e9 \u4e2d\u6587 \U0001f3ac '\\N\n"
        encoded = literal(text).removeprefix('CONVERT(0x').removesuffix(' USING utf8mb4)')
        self.assertEqual(bytes.fromhex(encoded).decode('utf-8'), text)
        self.assertEqual(len(expected_schema()), 9)
        self.assertIn('DECIMAL(20,16)', expected_schema()['movie'])
        self.assertEqual(normalized_check('((`vote_average` is null) or (`vote_average` between 0 and 10))'),
                         normalized_check('vote_average IS NULL OR vote_average BETWEEN 0 AND 10'))


if __name__ == '__main__':
    unittest.main()
