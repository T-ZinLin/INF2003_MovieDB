"""Explicit opt-in CLI runner; prepare_import.py never invokes this module.

Feed SQL to a fresh mysql/mariadb batch process, so the first SQL error exits
and closes the connection. Expand the one schema SOURCE locally before sending
SQL; this avoids client-specific SOURCE error-continuation behavior.
"""

import argparse
import json
import subprocess
import tempfile

try:
    from .prepare_import import ROOT, TABLES, sha256
except ImportError:
    from prepare_import import ROOT, TABLES, sha256

SCRIPTS = {'create': 'create_database.sql', 'import': 'import_data.sql',
           'validate': 'post_import_validation.sql', 'schema-check': 'schema_validation.sql'}


def sql_text(action):
    text = (ROOT / 'sql' / SCRIPTS[action]).read_text(encoding='utf-8')
    if action == 'create':
        text = text.replace('SOURCE sql/schema.sql;',
                            (ROOT / 'sql/schema.sql').read_text(encoding='utf-8'))
    return text


def verify_transport():
    manifest = json.loads((ROOT / 'data/import/manifest.json').read_text(encoding='utf-8'))
    reviewed = json.loads((ROOT / 'docs/datatype_review.json').read_text(encoding='utf-8'))
    for table, stem, _ in TABLES:
        record = manifest['files'][stem]
        if record['table'] != table or record['rows'] != reviewed['counts'][stem]:
            raise ValueError(f'{stem}: counts differ from the reviewed SQL import contract')
        source_hash = sha256(ROOT / f'data/processed/{stem}.csv')
        if source_hash != record['source_sha256'] or source_hash != reviewed['processed_sha256'][stem + '.csv']:
            raise ValueError(f'{stem}: processed data changed; review and regenerate import files')
        if sha256(ROOT / f'data/import/{stem}.tsv') != record['transport_sha256']:
            raise ValueError(f'{stem}: transport file changed; regenerate it before importing')


def client_command(action, client, host, port, user):
    command = [client, '--no-defaults', '--batch', '--skip-force', '--skip-reconnect',
            '--binary-mode=1', '--default-character-set=utf8mb4',
            '--local-infile=' + ('1' if action == 'import' else '0'),
            '--protocol=TCP', '--host=' + host, '--port=' + str(port),
            '--user=' + user, '--password']
    if action != 'create':
        command.append('--database=movie_industry_db')
    return command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=SCRIPTS)
    parser.add_argument('--client', default='mysql', help='mysql/mariadb executable or full Windows path')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=3306)
    parser.add_argument('--user', required=True)
    args = parser.parse_args()
    if args.action == 'import':
        verify_transport()
    command = client_command(args.action, args.client, args.host, args.port, args.user)
    # A real input file makes mysql/mariadb use batch mode, with no SOURCE nesting.
    with tempfile.TemporaryFile() as stream:
        stream.write(sql_text(args.action).encode('utf-8'))
        stream.seek(0)
        subprocess.run(command, stdin=stream, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
