"""Create a full application-database dump outside Git using the saved login.

No SQL writes or restore operations are executed. Each run reserves a new backup
directory; a dump is labelled .sql only after mysqldump succeeds and is nonempty.
"""

import argparse
import json
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SGT = timezone(timedelta(hours=8))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--login-path', default='movie_stage1b')
    args = parser.parse_args()
    dump = Path(r'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe')
    stamp = datetime.now(SGT).strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:8]
    directory = ROOT.parent / (ROOT.name + '_backups') / stamp
    directory = directory.resolve()
    if directory == ROOT or ROOT in directory.parents:
        raise RuntimeError('Backup directory must be outside the repository')
    directory.mkdir(parents=True, exist_ok=False)
    partial = directory/'movie_industry_db.sql.partial'
    target = directory/'movie_industry_db.sql'
    report = {'status':'INCOMPLETE','database':'movie_industry_db',
              'started_at':datetime.now(SGT).isoformat(),'path':str(target)}
    command = [str(dump), '--no-defaults', '--login-path='+args.login_path,
               '--protocol=TCP','--host=127.0.0.1','--port=3306',
               '--single-transaction','--quick','--skip-lock-tables',
               '--default-character-set=utf8mb4','--hex-blob',
               '--routines','--events','--triggers','--no-tablespaces',
               '--set-gtid-purged=OFF','--result-file='+str(partial),
               '--databases','movie_industry_db']
    print('Creating backup outside the repository:',target,flush=True)
    print('Keep the database schema unchanged while the dump runs.',flush=True)
    try:
        result = subprocess.run(command, capture_output=True)
        report['mysqldump_exit'] = result.returncode
        report['stderr_present'] = bool(result.stderr.strip())
        if result.returncode:
            match = re.search(rb'(?:error:|ERROR)\s*(\d+)',result.stderr,re.I)
            raise RuntimeError('mysqldump failed; exit '+str(result.returncode)+
                               ('; MySQL error '+match[1].decode() if match else ''))
        if not partial.is_file() or partial.stat().st_size == 0:
            raise RuntimeError('Dump is missing or empty')
        if target.exists():
            raise RuntimeError('Refusing to overwrite an existing backup')
        partial.rename(target)
        report['size_bytes'] = target.stat().st_size
        report['status'] = 'PASS'
        report['restore_instructions'] = [
            'Not executed. Configure YOUR_RESTORE_TARGET as a login path for the intended restore server.',
            'Run the following in Windows Command Prompt (cmd.exe), not PowerShell:',
            '"'+str(dump.with_name('mysql.exe'))+'" --no-defaults --login-path=YOUR_RESTORE_TARGET --default-character-set=utf8mb4 --binary-mode=1 --skip-force < "'+str(target)+'"',
            'The dump includes database selection/creation and table definitions/data. Restore can replace existing tables; use the intended restore target.'
        ]
        print('PASS:',target,flush=True)
        print('Size:',report['size_bytes'],'bytes',flush=True)
    except (Exception,KeyboardInterrupt) as exc:
        report['status'] = 'FAIL'
        report['error'] = str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        print('Backup failed:',report['error'],flush=True)
    finally:
        report['finished_at'] = datetime.now(SGT).isoformat()
        (directory/'backup_info.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print('Backup record:',directory/'backup_info.json',flush=True)
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    sys.exit(main())
