"""Two isolated Stage 1C loads; never imports production data.

Run from the user's authenticated PowerShell. --enable-local-infile explicitly
permits temporarily enabling the global setting, restoring its original value
in finally. Uses a uniquely named InnoDB scratch table cloned from Movie, and
the actual import SQL's session settings, LOAD syntax and diagnostic guard.
"""

import argparse
import csv
import json
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

try:
    from .prepare_import import ROOT, MOVIE_COLUMNS, convert_file, encode_field
    from .verify_live_schema import Client, counts, require
except ImportError:
    from prepare_import import ROOT, MOVIE_COLUMNS, convert_file, encode_field
    from verify_live_schema import Client, counts, require


def load_sql(source, path, table, expected_rows):
    """Reuse only the first load block, changing its file/table/count targets."""
    require(re.fullmatch(r'__stage1c_smoke_[a-f0-9]{32}', table), 'Invalid scratch table name')
    prefix = source[source.index('USE `movie_industry_db`;'):source.index('START TRANSACTION;')]
    start = source.index("LOAD DATA LOCAL INFILE 'data/import/movies.tsv'")
    block = source[start:source.index('-- Genre:', start)]
    require(block.count('LOAD DATA LOCAL INFILE') == 1, 'Unexpected import script layout')
    block = block.replace("'data/import/movies.tsv'", "'" + path.as_posix().replace("'", "''") + "'", 1)
    block = block.replace('INTO TABLE `Movie`', f'INTO TABLE `{table}`', 1)
    block = block.replace('1499494', str(expected_rows))
    require('data/import/' not in block and 'INTO TABLE `Movie`' not in block, 'Unsafe load target')
    return prefix + '\nSTART TRANSACTION;\n' + block + '\nCOMMIT;\n'


def execute_load(client, sql):
    command = [arg if arg != '--local-infile=0' else '--local-infile=1' for arg in client.command]
    result = subprocess.run(command, input=sql.encode('utf-8'), capture_output=True, cwd=ROOT, timeout=30)
    match = re.search(rb'ERROR\s+(\d+)', result.stderr)
    diagnostic = [line.split('\t') for line in result.stdout.decode('utf-8').splitlines()
                  if line.startswith('Movie\t')]
    require(len(diagnostic) == 1 and len(diagnostic[0]) == 4,
            'Load did not reach its diagnostic guard; error code ' + (match[1].decode() if match else 'unknown'))
    row = diagnostic[0]
    return {'client_exit':result.returncode, 'error_code':int(match[1]) if match else None,
            'loaded_rows':int(row[1]), 'expected_rows':int(row[2]), 'conditions':int(row[3])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--enable-local-infile', action='store_true')
    parser.add_argument('--login-path', default='movie_stage1b')
    parser.add_argument('--client', default=r'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe')
    args = parser.parse_args()
    client = Client(args.client, args.login_path)
    report = {'status':'INCOMPLETE', 'full_import_executed':False}
    table = '__stage1c_smoke_' + uuid.uuid4().hex
    created = changed = False
    initial = None
    try:
        initial = int(client.run('SELECT @@global.local_infile;').strip())
        report['local_infile_before'] = initial
        require(all(n == 0 for n in counts(client).values()), 'Production tables must be empty')
        if not initial:
            require(args.enable_local_infile,
                    'LOCAL INFILE is OFF. Rerun with --enable-local-infile to enable it temporarily and restore OFF afterward.')
            print('Temporarily enabling server LOCAL INFILE for two isolated fixture loads.', flush=True)
            client.run('SET GLOBAL local_infile=ON;')
            changed = True
        source = (ROOT/'sql/import_data.sql').read_text(encoding='utf-8')
        client.run(f'CREATE TABLE `{table}` LIKE Movie;', True)
        created = True
        with tempfile.TemporaryDirectory(prefix='inf2003_smoke_') as temporary:
            directory = Path(temporary)
            csv_path, good_path, bad_path = directory/'good.csv', directory/'good.tsv', directory/'bad.tsv'
            row = dict.fromkeys(MOVIE_COLUMNS, '')
            row.update(movie_id='1', title='Test, "Caf\u00e9 \u4e2d\u6587 \U0001f3ac"',
                       original_title='None', tagline='NA', status='null',
                       overview='Tab\tnewline\nbackslash \\N', adult='True',
                       release_date='2026-10-26', popularity='0.1928571428571428')
            with csv_path.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, MOVIE_COLUMNS, lineterminator='\n')
                writer.writeheader(); writer.writerow(row)
            convert_file(csv_path, good_path, MOVIE_COLUMNS)
            success = execute_load(client, load_sql(source, good_path, table, 1))
            require(success == {'client_exit':0,'error_code':None,'loaded_rows':1,'expected_rows':1,'conditions':0}, 'Successful fixture load failed')
            observed = client.rows(f"SELECT JSON_OBJECT('title',title,'original_title',original_title,'tagline',tagline,'status',status,'overview',overview,'adult',adult,'date',CAST(release_date AS CHAR),'popularity',CAST(popularity AS CHAR),'budget_is_null',budget IS NULL) FROM `{table}`;", True)
            expected = {key:row[key] for key in ('title','original_title','tagline','status','overview')}
            expected.update(adult=1,date='2026-10-26',popularity='0.1928571428571428',budget_is_null=1)
            require(observed == [expected], 'Loaded fixture values differ from source')
            report['successful_load'] = {**success, 'exact_values_verified':True, 'committed_visible_from_new_connection':True}
            client.run(f'DELETE FROM `{table}`;', True)  # Committed fixture cleanup before the next transaction.
            # Deliberately corrupt a numeric value AFTER preparation. The real
            # preparation rejects it; this specifically exercises the SQL guard.
            header, valid = good_path.read_text(encoding='utf-8').splitlines()
            invalid = valid.split('\t')
            invalid[0] = '2'
            invalid[MOVIE_COLUMNS.index('popularity')] = encode_field('invalid_decimal')
            bad_path.write_text(header+'\n'+valid+'\n'+'\t'.join(invalid)+'\n', encoding='utf-8', newline='')
            failure = execute_load(client, load_sql(source, bad_path, table, 2))
            require(failure['client_exit'] != 0 and failure['error_code'] == 1062 and failure['conditions'] > 0,
                    'Intentional failure was not detected by the existing diagnostic guard')
            remaining = int(client.run(f'SELECT COUNT(*) FROM `{table}`;', True).strip())
            require(remaining == 0, 'Failed import left committed scratch rows')
            report['intentional_failure'] = {**failure, 'rows_after_disconnect':remaining, 'rollback_verified':True}
            print('PASS: successful load preserved values; intentional failure triggered the guard and rolled back.', flush=True)
        report['status'] = 'PASS'
    except Exception as exc:
        report['status'] = 'FAIL'
        report['error'] = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print(report['error'], flush=True)
    finally:
        errors = []
        if created:
            try:
                client.run(f'DROP TABLE `{table}`;', True)
                report['scratch_table_removed'] = True
            except Exception:
                errors.append('Scratch-table cleanup failed: '+table)
        if changed:
            try:
                client.run('SET GLOBAL local_infile=OFF;')
            except Exception:
                errors.append('Could not restore LOCAL INFILE=OFF; administrator action required')
        if initial is not None:
            try:
                report['local_infile_after'] = int(client.run('SELECT @@global.local_infile;').strip())
                report['production_counts_after'] = counts(client)
                require(report['local_infile_after'] == initial and all(n == 0 for n in report['production_counts_after'].values()), 'Final server/table state differs from expected')
            except Exception:
                errors.append('Final state verification failed')
        if errors:
            report['status'] = 'FAIL'
            report['cleanup_errors'] = errors
        destination = ROOT/'docs/stage1c_smoke_results.json'
        destination.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
        print(report['status'], '-', destination, flush=True)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
