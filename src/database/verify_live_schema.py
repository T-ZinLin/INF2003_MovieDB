"""Opt-in Stage 1B: deploy the existing schema and test EMPTY local tables.

Uses a login path configured by the user; never reads or prints its credentials.
Does not run LOAD DATA, change server variables, reset schemas or run the ETL.
DDL is completed before test transactions. Expected SQL errors close their
connections and roll back test fixtures. The small COMMIT test has explicit,
tag-restricted cleanup in a finally block. Run in the user's own PowerShell.
"""

import argparse
import json
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from .prepare_import import ROOT, TABLES, sha256
    from .run_sql import sql_text, verify_transport
except ImportError:
    from prepare_import import ROOT, TABLES, sha256
    from run_sql import sql_text, verify_transport

DB = 'movie_industry_db'
SGT = timezone(timedelta(hours=8), name='Asia/Singapore')
MID = 18446744073709550001
LID = 4294967001
LOOKUPS = [('Genre', 'genre_id', 'Movie_Genre'),
           ('Production_Company', 'company_id', 'Movie_Company'),
           ('Country', 'country_id', 'Movie_Country'),
           ('Language', 'language_id', 'Movie_Language')]
TEST_MODE = "SET SESSION sql_mode='STRICT_ALL_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';"


def literal(value):
    """UTF-8 SQL text without reliance on quoting/backslash SQL modes."""
    return "CONVERT(0x" + value.encode('utf-8').hex() + " USING utf8mb4)"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class Client:
    def __init__(self, executable, login_path):
        self.command = [str(executable), '--no-defaults', '--login-path=' + login_path,
                        '--protocol=TCP', '--host=127.0.0.1', '--port=3306',
                        '--connect-timeout=5', '--batch', '--raw', '--skip-column-names',
                        '--skip-force', '--skip-reconnect', '--binary-mode=1',
                        '--default-character-set=utf8mb4', '--local-infile=0']

    def run(self, sql, database=False, expected_error=None):
        prefix = f'USE `{DB}`;\n{TEST_MODE}\n' if database else ''
        result = subprocess.run(self.command, input=(prefix + sql).encode('utf-8'),
                                capture_output=True, cwd=ROOT, timeout=120)
        stderr = result.stderr.decode('utf-8', errors='replace')
        match = re.search(r'ERROR\s+(\d+)', stderr)
        code = int(match[1]) if match else None
        if expected_error is not None:
            require(result.returncode != 0 and code == expected_error,
                    f'Expected MySQL error {expected_error}; got exit {result.returncode}, code {code}')
            return ''
        # Deliberately do not echo stderr: authentication errors can name accounts.
        require(result.returncode == 0, f'MySQL command failed: exit {result.returncode}, error code {code}')
        return result.stdout.decode('utf-8')

    def rows(self, sql, database=False):
        return [json.loads(line) for line in self.run(sql, database).splitlines() if line]


def fingerprints():
    paths = list((ROOT/'data/processed').glob('*.csv'))
    paths += list((ROOT/'data/import').glob('*.tsv')) + [ROOT/'data/import/manifest.json']
    return {str(path.relative_to(ROOT)): sha256(path) for path in paths}


def counts(client):
    return {table: int(client.run(f'SELECT COUNT(*) FROM `{table}`;', True).strip())
            for table, _, _ in TABLES}


def expected_schema():
    ddl = re.sub(r'--[^\n]*', '', (ROOT/'sql/schema.sql').read_text(encoding='utf-8'))
    bodies = dict(re.findall(r'CREATE TABLE `([^`]+)`\s*\((.*?)\)\s*ENGINE=', ddl, re.S))
    return {table.lower(): body for table, body in bodies.items()}


def normalized_check(text):
    return re.sub(r'[\s`()]+', '', text).lower()


def index_parts(definition):
    return [(name, 'D' if direction == 'DESC' else 'A')
            for name, direction in re.findall(r'`([^`]+)`\s*(ASC|DESC)?', definition)]


def verify_metadata(client):
    scope = f"TABLE_SCHEMA='{DB}'"
    tables = client.rows(f"SELECT JSON_OBJECT('table',LOWER(TABLE_NAME),'engine',ENGINE,'format',ROW_FORMAT,'collation',TABLE_COLLATION) FROM information_schema.TABLES WHERE {scope};")
    columns = client.rows(f"SELECT JSON_OBJECT('table',LOWER(TABLE_NAME),'position',ORDINAL_POSITION,'name',COLUMN_NAME,'type',COLUMN_TYPE,'nullable',IS_NULLABLE,'default',COLUMN_DEFAULT,'extra',EXTRA,'collation',COLLATION_NAME) FROM information_schema.COLUMNS WHERE {scope} ORDER BY TABLE_NAME,ORDINAL_POSITION;")
    keys = client.rows(f"SELECT JSON_OBJECT('table',LOWER(TABLE_NAME),'name',INDEX_NAME,'unique',1-NON_UNIQUE,'position',SEQ_IN_INDEX,'column',COLUMN_NAME,'direction',COLLATION,'prefix',SUB_PART,'type',INDEX_TYPE,'visible',IS_VISIBLE) FROM information_schema.STATISTICS WHERE {scope} ORDER BY TABLE_NAME,INDEX_NAME,SEQ_IN_INDEX;")
    fks = client.rows(f"SELECT JSON_OBJECT('table',LOWER(k.TABLE_NAME),'name',k.CONSTRAINT_NAME,'column',k.COLUMN_NAME,'parent',LOWER(k.REFERENCED_TABLE_NAME),'parent_column',k.REFERENCED_COLUMN_NAME,'delete',r.DELETE_RULE,'update',r.UPDATE_RULE) FROM information_schema.KEY_COLUMN_USAGE k JOIN information_schema.REFERENTIAL_CONSTRAINTS r ON r.CONSTRAINT_SCHEMA=k.CONSTRAINT_SCHEMA AND r.TABLE_NAME=k.TABLE_NAME AND r.CONSTRAINT_NAME=k.CONSTRAINT_NAME WHERE k.TABLE_SCHEMA='{DB}' AND k.REFERENCED_TABLE_NAME IS NOT NULL;")
    checks = client.rows(f"SELECT JSON_OBJECT('table',LOWER(t.TABLE_NAME),'name',t.CONSTRAINT_NAME,'enforced',t.ENFORCED,'clause',c.CHECK_CLAUSE) FROM information_schema.TABLE_CONSTRAINTS t JOIN information_schema.CHECK_CONSTRAINTS c ON c.CONSTRAINT_SCHEMA=t.CONSTRAINT_SCHEMA AND c.CONSTRAINT_NAME=t.CONSTRAINT_NAME WHERE t.TABLE_SCHEMA='{DB}' AND t.CONSTRAINT_TYPE='CHECK';")
    expected = expected_schema()
    require({r['table'] for r in tables} == set(expected), 'Unexpected/missing database tables')
    for row in tables:
        require(row['engine'] == 'InnoDB' and row['format'] == 'Dynamic', 'Engine/row format mismatch')
        require(row['collation'] == ('utf8mb4_unicode_ci' if row['table'] == 'movie' else 'utf8mb4_bin'), 'Table collation mismatch')
    expected_columns, expected_indexes, expected_fks, expected_checks = [], {}, {}, {}
    for table, body in expected.items():
        for position, (name, definition) in enumerate(re.findall(r'^\s*`([^`]+)`\s+(.+?)(?:,)?$', body, re.M), 1):
            kind = re.match(r'(?:BIGINT|INT|BOOLEAN|DATE|TEXT|VARCHAR\(\d+\)|DECIMAL\(\d+,\d+\))(?: UNSIGNED)?', definition)[0].lower()
            if kind == 'boolean':
                kind = 'tinyint(1)'
            expected_columns.append((table, position, name, kind, 'NO' if 'NOT NULL' in definition else 'YES'))
        primary = re.search(r'PRIMARY KEY\s*\(([^)]+)\)', body)[1]
        expected_indexes[(table, 'PRIMARY')] = (1, index_parts(primary))
        for unique, name, parts in re.findall(r'(UNIQUE )?KEY\s+`([^`]+)`\s*\(([^)]+)\)', body):
            expected_indexes[(table, name)] = (int(bool(unique)), index_parts(parts))
        for name, col, parent, remote in re.findall(r'CONSTRAINT `([^`]+)` FOREIGN KEY \(`([^`]+)`\) REFERENCES `([^`]+)` \(`([^`]+)`\)', body):
            expected_fks[(table, name)] = (col, parent.lower(), remote, 'RESTRICT', 'RESTRICT')
        for name, clause in re.findall(r'CONSTRAINT `([^`]+)` CHECK \((.*?)\),?\s*$', body, re.M):
            expected_checks[(table, name)] = normalized_check(clause)
    actual_columns = [(r['table'],r['position'],r['name'],r['type'].lower(),r['nullable']) for r in columns]
    require(sorted(actual_columns) == sorted(expected_columns), 'Column order/type/nullability mismatch')
    require(all(r['default'] is None and r['extra'] == '' for r in columns), 'Unexpected column default or generated/auto-increment attribute')
    for row in columns:
        if row['collation'] is not None:
            require(row['collation'] == ('utf8mb4_unicode_ci' if row['table']=='movie' else 'utf8mb4_bin'), 'Column collation mismatch')
    actual_indexes = {}
    for row in keys:
        require(row['prefix'] is None and row['type']=='BTREE' and row['visible']=='YES', 'Unexpected prefix, index type or visibility')
        key = (row['table'],row['name'])
        actual_indexes.setdefault(key,(row['unique'],[]))[1].append((row['column'], row['direction']))
    require(actual_indexes == expected_indexes, 'Index name/order/direction/uniqueness mismatch')
    require({(r['table'],r['name']):(r['column'],r['parent'],r['parent_column'],r['delete'],r['update']) for r in fks} == expected_fks, 'Foreign-key endpoint/action mismatch')
    require(all(r['enforced']=='YES' for r in checks), 'A CHECK constraint is not enforced')
    require({(r['table'],r['name']):normalized_check(r['clause']) for r in checks} == expected_checks, 'CHECK clause/name mismatch')
    require(len(expected_checks)==17 and len(expected_indexes)==25 and len(fks)==8, 'Unexpected schema contract totals')
    return {'tables':len(tables),'columns':len(columns),'primary_keys':9,'foreign_keys':len(fks),
            'unique_name_indexes':4,'check_constraints':len(checks),'physical_indexes':len(actual_indexes),
            'all_checks_enforced':True,'exact_metadata_match':True}


def test_integrity(client, results):
    tag = '__INF2003_STAGE1B_' + uuid.uuid4().hex
    title = tag + ' Caf\u00e9 \u4e2d\u6587 \U0001f3ac'
    movie = f"INSERT INTO Movie(movie_id,title) VALUES({MID},{literal(title)});"
    parents = movie + ''.join(f'INSERT INTO `{t}`(`{key}`,name) VALUES({LID},{literal(tag)});' for t,key,_ in LOOKUPS)

    def error_test(name, statement, code, seed=''):
        client.run('START TRANSACTION;'+seed+statement, True, expected_error=code)
        results.append({'test':name,'result':'PASS','expected_mysql_error':code})

    # CHECK violations whose datatypes themselves accept the input.
    for field, value, label in [('movie_id','0','positive_movie_id'), ('title',literal('   '),'nonempty_title'),
                                ('popularity','-0.1','nonnegative_popularity'), ('vote_average','11','rating_range'),
                                ('adult','2','boolean_domain')]:
        cols = ['movie_id','title'] + ([field] if field not in ('movie_id','title') else [])
        vals = ['0' if field=='movie_id' else str(MID), literal('   ') if field=='title' else literal(title)]
        if field not in ('movie_id','title'):
            vals.append(value)
        error_test('CHECK '+label, f"INSERT INTO Movie({','.join(cols)}) VALUES({','.join(vals)});",3819)
    for table, key, _ in LOOKUPS:
        error_test('CHECK '+table+' positive ID', f'INSERT INTO `{table}`(`{key}`,name) VALUES(0,{literal(tag)});',3819)
        error_test('CHECK '+table+' nonempty name', f"INSERT INTO `{table}`(`{key}`,name) VALUES({LID},'   ');",3819)
    # Unsigned range validation rejects these before their CHECK is evaluated.
    for field in ('budget','revenue','runtime','vote_count'):
        error_test('Unsigned range '+field, f'INSERT INTO Movie(movie_id,title,`{field}`) VALUES({MID},{literal(title)},-1);',1264)
    for table,key,junction in LOOKUPS:
        error_test('FK '+junction+' movie', f'INSERT INTO `{junction}` VALUES({MID+1},{LID});',1452,parents)
        error_test('FK '+junction+' lookup', f'INSERT INTO `{junction}` VALUES({MID},{LID+1});',1452,parents)
        error_test('Unique name '+table, f'INSERT INTO `{table}` VALUES({LID+1},{literal(tag)});',1062,parents)
        error_test('PK '+table, f'INSERT INTO `{table}` VALUES({LID},{literal(tag+" other")});',1062,parents)
        link=f'INSERT INTO `{junction}` VALUES({MID},{LID});'
        error_test('PK '+junction,link+link,1062,parents)
    error_test('PK Movie',movie,1062,movie)

    case_sql='START TRANSACTION;'+parents
    for table,key,_ in LOOKUPS:
        case_sql+=f'INSERT INTO `{table}` VALUES({LID+1},{literal(tag.lower())});'
        case_sql+=f"SELECT JSON_OBJECT('table','{table}','rows',COUNT(*),'distinct_binary_names',COUNT(DISTINCT BINARY name)) FROM `{table}`;"
    case_rows=client.rows(case_sql+'ROLLBACK;',True)
    require(len(case_rows)==4 and all(r['rows']==2 and r['distinct_binary_names']==2 for r in case_rows),'Case-sensitive identity test failed')
    results.append({'test':'Case-sensitive identities in all four lookup unique indexes','result':'PASS'})

    text='NA | None | null | \\N | quote " | tab\t | newline\n | '+title
    value_sql=f"""START TRANSACTION;
INSERT INTO Movie(movie_id,title,overview,release_date,adult,runtime,budget,revenue,popularity,vote_average,vote_count)
VALUES({MID},{literal(title)},{literal(text)},'2026-10-26',1,14400,999999999,4999999999,0.1928571428571428,8.364,34495);
SELECT JSON_OBJECT('title',title,'overview',overview,'date',CAST(release_date AS CHAR),'adult',adult,
 'runtime',runtime,'budget',CAST(budget AS CHAR),'revenue',CAST(revenue AS CHAR),
 'popularity',CAST(popularity AS CHAR),'rating',CAST(vote_average AS CHAR),'votes',vote_count)
FROM Movie WHERE movie_id={MID};
INSERT INTO Movie(movie_id,title,adult,budget,revenue,runtime,vote_count,popularity,vote_average)
VALUES({MID+1},{literal(tag)},0,18446744073709551615,18446744073709551615,4294967295,4294967295,9999.9999999999999999,10);
SELECT JSON_OBJECT('adult',adult,'budget',CAST(budget AS CHAR),'revenue',CAST(revenue AS CHAR),
 'runtime',runtime,'votes',vote_count,'popularity',CAST(popularity AS CHAR),'rating',CAST(vote_average AS CHAR)) FROM Movie WHERE movie_id={MID+1};
INSERT INTO Movie(movie_id,title) VALUES({MID+2},{literal(tag)});
SELECT JSON_OBJECT('nulls_ok',budget IS NULL AND revenue IS NULL AND runtime IS NULL AND adult IS NULL AND release_date IS NULL) FROM Movie WHERE movie_id={MID+2};
ROLLBACK;"""
    values=client.rows(value_sql,True)
    require(values[0]=={'title':title,'overview':text,'date':'2026-10-26','adult':1,'runtime':14400,'budget':'999999999','revenue':'4999999999','popularity':'0.1928571428571428','rating':'8.364','votes':34495},'Representative scalar/Unicode round-trip failed')
    require(values[1]=={'adult':0,'budget':'18446744073709551615','revenue':'18446744073709551615','runtime':4294967295,'votes':4294967295,'popularity':'9999.9999999999999999','rating':'10.000'},'Numeric boundary round-trip failed')
    require(values[2]['nulls_ok']==1,'SQL NULL handling failed')
    require(all(n==0 for n in counts(client).values()),'ROLLBACK/failed-statement cleanup left test rows')
    results.append({'test':'Exact decimals, unsigned bounds, dates, booleans, NULLs, literal text and Unicode','result':'PASS'})
    results.append({'test':'ROLLBACK and failed-statement disconnect leave all nine tables empty','result':'PASS'})

    # Only this test commits data. No DDL is mixed with any test transaction.
    cleanup=f"""START TRANSACTION;
DELETE j FROM Movie_Genre j JOIN Movie m ON m.movie_id=j.movie_id JOIN Genre g ON g.genre_id=j.genre_id
 WHERE j.movie_id={MID} AND j.genre_id={LID} AND BINARY m.title=BINARY {literal(title)} AND BINARY g.name=BINARY {literal(tag)};
DELETE FROM Movie WHERE movie_id={MID} AND BINARY title=BINARY {literal(title)};
DELETE FROM Genre WHERE genre_id={LID} AND BINARY name=BINARY {literal(tag)};
COMMIT;"""
    try:
        client.run('START TRANSACTION;'+movie+f'INSERT INTO Genre VALUES({LID},{literal(tag)});INSERT INTO Movie_Genre VALUES({MID},{LID});COMMIT;',True)
        committed=counts(client)  # New connections prove visibility after COMMIT.
        require(committed=={t:int(t in ('Movie','Genre','Movie_Genre')) for t,_,_ in TABLES},'Committed rows not visible from independent connections')
        results.append({'test':'COMMIT visible from independent connections','result':'PASS'})
    finally:
        client.run(cleanup,True)
    require(all(n==0 for n in counts(client).values()),'Committed test-row cleanup incomplete')
    results.append({'test':'Committed test data removed and deletion committed','result':'PASS'})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client',type=Path,default=Path(r'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe'))
    parser.add_argument('--login-path',default='movie_stage1b')
    args=parser.parse_args()
    client=Client(args.client,args.login_path)
    report={'stage':'1B','started_at':datetime.now(SGT).isoformat(),
            'status':'INCOMPLETE','tests':[],'full_bulk_import_executed':False,'global_settings_changed':False}
    report_path=ROOT/'docs/stage1b_live_results.json'
    before=None
    try:
        print('Checking reviewed input fingerprints and local MySQL connection...',flush=True)
        verify_transport()
        before=fingerprints()
        report['server']=client.rows("""SELECT JSON_OBJECT('version',VERSION(),'edition',@@version_comment,'port',@@port,
 'sql_mode',@@sql_mode,'local_infile',@@global.local_infile,'foreign_key_checks',@@foreign_key_checks,
 'unique_checks',@@unique_checks,'character_set_server',@@character_set_server,'collation_server',@@collation_server,
 'character_set_connection',@@character_set_connection,'collation_connection',@@collation_connection,
 'innodb_page_size',@@innodb_page_size,'innodb_default_row_format',@@innodb_default_row_format,
 'innodb_strict_mode',@@innodb_strict_mode,'innodb_flush_log_at_trx_commit',@@innodb_flush_log_at_trx_commit,
 'sync_binlog',@@sync_binlog,'lower_case_table_names',@@lower_case_table_names,'autocommit',@@autocommit);""")[0]
        config=report['server']
        require(config['version'].startswith('8.4.') and config['port']==3306,'Expected the intended local MySQL 8.4 server on port 3306')
        require(config['innodb_page_size']==16384,'Schema indexes target 16 KiB InnoDB pages')
        require(config['foreign_key_checks']==1 and config['unique_checks']==1,'FK/unique enforcement must be enabled')
        require(any(m in config['sql_mode'].split(',') for m in ('STRICT_ALL_TABLES','STRICT_TRANS_TABLES')),'Strict SQL mode is required')
        report['innodb']=client.rows("SELECT JSON_OBJECT('support',SUPPORT,'transactions',TRANSACTIONS,'xa',XA,'savepoints',SAVEPOINTS) FROM information_schema.ENGINES WHERE ENGINE='InnoDB';")[0]
        require(report['innodb']['support'] in ('YES','DEFAULT') and report['innodb']['transactions']=='YES','Transactional InnoDB unavailable')
        report['collations']=client.rows("SELECT JSON_OBJECT('name',COLLATION_NAME,'charset',CHARACTER_SET_NAME) FROM information_schema.COLLATIONS WHERE COLLATION_NAME IN ('utf8mb4_bin','utf8mb4_unicode_ci');")
        require(len(report['collations'])==2,'Required collations unavailable')
        grants=client.run('SHOW GRANTS FOR CURRENT_USER();')
        privileges=set()
        for line in grants.splitlines():
            match=re.match(r'GRANT (.*?) ON (.*?) TO ',line)
            if match and match[2].replace('`','') in ('*.*',DB+'.*'):
                privileges.update(part.strip() for part in match[1].split(','))
        required={'CREATE','REFERENCES','SELECT','INSERT','DELETE','CREATE TEMPORARY TABLES'}
        sufficient='ALL PRIVILEGES' in privileges or required.issubset(privileges)
        report['privileges_sufficient']=sufficient
        require(sufficient,'Required direct privileges were not verified; role-based grants need review. Account details were not logged')
        exists=int(client.run(f"SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='{DB}';").strip())
        if not exists:
            print('Creating the database and existing nine-table schema...',flush=True)
            client.run(sql_text('create'))
            report['schema_action']='Created using create_database.sql and unmodified schema.sql'
        else:
            report['schema_action']='Existing database: validate only; no reset or schema changes'
        client.run(sql_text('schema-check'),True)
        report['metadata']=verify_metadata(client)
        require(all(n==0 for n in counts(client).values()),'Refusing live test fixtures: all nine application tables must be empty')
        print('Schema metadata matches. Running controlled live integrity tests...',flush=True)
        test_integrity(client,report['tests'])
        report['final_table_counts']=counts(client)
        report['status']='PASS'
        report['stage_1c_ready_after']=[] if config['local_infile'] else ['Enable server LOCAL INFILE explicitly for the later approved import; currently OFF']
        report['not_tested']=['LOAD DATA LOCAL conversions and warning/rollback behavior','Full dataset import, performance and post-import reconciliation']
    except Exception as exc:
        report['status']='FAIL'
        # Errors generated here contain no CLI stderr or credentials.
        report['failure']=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        print('Stage 1B stopped:',report['failure'],flush=True)
    finally:
        if before is not None:
            try:
                report['processed_and_transport_files_unchanged']=before==fingerprints()
                if not report['processed_and_transport_files_unchanged']:
                    report['status']='FAIL'
            except Exception:
                report['processed_and_transport_files_unchanged']=False
                report['status']='FAIL'
        report['finished_at']=datetime.now(SGT).isoformat()
        report_path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print('Result:',report['status'],'Report:',report_path,flush=True)
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    sys.exit(main())
