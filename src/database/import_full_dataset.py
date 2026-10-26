"""Stage 1C-B: run the existing full import once, then essential checks.

Uses the existing login path in the user's PowerShell. --enable-local-infile
is explicit approval for temporary global enablement. Always restores OFF once
configuration has been checked. Never creates/resets schemas or prepares data.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

try:
    from .prepare_import import ROOT, TABLES
    from .run_sql import sql_text, verify_transport
    from .verify_live_schema import Client, counts, require, SGT, TEST_MODE
except ImportError:
    from prepare_import import ROOT, TABLES
    from run_sql import sql_text, verify_transport
    from verify_live_schema import Client, counts, require, SGT, TEST_MODE

COMMIT_MESSAGE = 'All nine loads committed with expected counts and no diagnostics'


def essential_queries():
    source = sql_text('validate')
    count_end = source.index('-- Primary-key uniqueness:')
    pk_end = source.index('-- Duplicate junction pairs:')
    fk_start = source.index('-- Orphan foreign keys:')
    fk_end = source.index('-- NULLs distinguish')
    return {'counts': source[:count_end], 'duplicates': source[count_end:pk_end],
            'orphans': source[fk_start:fk_end]}


def checked_rows(client, sql):
    # These full-table read-only checks may legitimately exceed the small
    # fixture client's 120-second timeout. No arbitrary import timeout either.
    text = 'USE movie_industry_db;\n' + TEST_MODE + '\n' + sql
    result = subprocess.run(client.command, input=text.encode('utf-8'),
                            capture_output=True, cwd=ROOT)
    match = re.search(rb'ERROR\s+(\d+)', result.stderr)
    require(result.returncode == 0, 'Post-import query failed; error code '+(match[1].decode() if match else 'unknown'))
    return [line.split('\t') for line in result.stdout.decode('utf-8').splitlines() if line]


def import_once(client, report):
    command = [arg if arg != '--local-infile=0' else '--local-infile=1' for arg in client.command]
    command.append('--unbuffered')
    process = None
    names = {table for table,_,_ in TABLES}
    with tempfile.TemporaryFile() as script, tempfile.TemporaryFile() as errors:
        script.write(sql_text('import').encode('utf-8'))
        script.seek(0)
        try:
            process = subprocess.Popen(command, stdin=script, stdout=subprocess.PIPE,
                                       stderr=errors, cwd=ROOT)
            for raw in process.stdout:
                line = raw.decode('utf-8').rstrip('\r\n')
                parts = line.split('\t')
                if len(parts)==4 and parts[0] in names:
                    row = {'table':parts[0], 'loaded_rows':int(parts[1]),
                           'expected_rows':int(parts[2]), 'conditions':int(parts[3])}
                    report['load_diagnostics'].append(row)
                    print(f"{parts[0]}: {int(parts[1]):,} rows, {parts[3]} diagnostics", flush=True)
                elif line == COMMIT_MESSAGE:
                    report['commit_marker_seen'] = True
                elif line:
                    report['unexpected_output_lines'] += 1
            report['client_exit'] = process.wait()
            errors.seek(0)
            stderr = errors.read()
            match = re.search(rb'ERROR\s+(\d+)', stderr)
            report['mysql_error_code'] = int(match[1]) if match else None
            report['client_stderr_present'] = bool(stderr.strip())
            report['transaction_committed'] = report['client_exit']==0 and report['commit_marker_seen']
            require(report['transaction_committed'], 'Import did not confirm COMMIT; do not retry until its state is reviewed')
            require(not report['client_stderr_present'] and report['unexpected_output_lines']==0,
                    'Import committed, but unexpected client output requires review')
        finally:
            if process is not None:
                if process.poll() is None:
                    process.terminate()
                    process.wait()
                if process.stdout:
                    process.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--enable-local-infile', action='store_true')
    parser.add_argument('--login-path', default='movie_stage1b')
    parser.add_argument('--client', default=r'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe')
    args = parser.parse_args()
    client = Client(args.client,args.login_path)
    report = {'stage':'1C-B', 'status':'INCOMPLETE', 'started_at':datetime.now(SGT).isoformat(),
              'import_attempted':False, 'transaction_committed':False, 'commit_marker_seen':False,
              'load_diagnostics':[], 'unexpected_output_lines':0}
    restore_off = False
    try:
        print('Verifying existing transport fingerprints and empty production tables...',flush=True)
        verify_transport()
        report['transport_verified'] = True
        report['rows_before'] = counts(client)
        require(all(value==0 for value in report['rows_before'].values()),
                'Import refused: production tables are not empty. No reset or duplicate import was attempted.')
        initial = int(client.run('SELECT @@global.local_infile;').strip())
        report['local_infile_before'] = initial
        require(initial==1 or args.enable_local_infile, 'LOCAL INFILE is OFF; explicit approval to enable it is required')
        restore_off = True
        if initial==0:
            client.run('SET GLOBAL local_infile=ON;')
        print('Executing the existing import_data.sql once. This may take several minutes.',flush=True)
        report['import_attempted'] = True
        import_once(client, report)
        reviewed = json.loads((ROOT/'docs/datatype_review.json').read_text(encoding='utf-8'))['counts']
        expected = {table:reviewed[stem] for table,stem,_ in TABLES}
        diagnostics = report['load_diagnostics']
        require(len(diagnostics)==9 and [r['table'] for r in diagnostics]==[t for t,_,_ in TABLES],
                'Missing or unexpected load diagnostics')
        require(all(r['loaded_rows']==r['expected_rows']==expected[r['table']] and r['conditions']==0 for r in diagnostics),
                'Load counts or diagnostics differ from the reviewed contract')
        print('COMMIT confirmed. Checking row counts, primary-key duplicates and orphan references...',flush=True)
        queries = essential_queries()
        rows = checked_rows(client, queries['counts'])
        actual = {r[0]:int(r[1]) for r in rows}
        report['actual_counts'] = actual
        report['total_rows'] = sum(actual.values())
        require(len(rows)==9 and actual==expected and report['total_rows']==5544613 and all(int(r[3])==1 for r in rows),
                'Post-import row counts differ from expectations')
        duplicate_rows = checked_rows(client, queries['duplicates'])
        orphan_rows = checked_rows(client, queries['orphans'])
        report['duplicate_pk_rows'] = {r[0]:int(r[1]) for r in duplicate_rows}
        report['orphan_fk_rows'] = {r[0]:int(r[1]) for r in orphan_rows}
        require(len(duplicate_rows)==9 and all(int(r[1])==0 for r in duplicate_rows), 'Duplicate-key check failed')
        require(len(orphan_rows)==8 and all(int(r[1])==0 for r in orphan_rows), 'Foreign-key check failed')
        report['status'] = 'PASS'
    except (Exception, KeyboardInterrupt) as exc:
        report['status'] = 'FAIL'
        report['error'] = str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        print('Stopped:',report['error'],flush=True)
    finally:
        if restore_off:
            try:
                client.run('SET GLOBAL local_infile=OFF;')
                report['local_infile_after'] = int(client.run('SELECT @@global.local_infile;').strip())
                require(report['local_infile_after']==0,'LOCAL INFILE was not restored to OFF')
            except Exception:
                report['status'] = 'FAIL'
                report['cleanup_error'] = 'Could not confirm LOCAL INFILE=OFF; manual administrator action required'
        report['finished_at'] = datetime.now(SGT).isoformat()
        destination = ROOT/'docs/stage1cb_import_results.json'
        destination.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(report['status'],'-',destination,flush=True)
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    sys.exit(main())
