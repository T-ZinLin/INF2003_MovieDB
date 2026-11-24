# Live database integration recovery — 13 November 2026

**Recovered and verified against the existing local databases.** Use
<http://127.0.0.1:5000/> and <http://127.0.0.1:5000/demo-movies>.
UI-2 through UI-5 are unchanged. Stage 4E has not begun.

## Causes and recovery

| Issue | Observed cause | Resolution |
| --- | --- | --- |
| Catalogue profile HTTP 503 | No `mongod` process/listener for the existing catalogue on 27017; the application's Mongo server-selection request timed out | Started the installed binary with the existing catalogue `mongod.cfg` and populated data directory |
| Demo activation refused | The first failing activation call was `catalogue.client.admin.command("hello")` in `app/demo_setup.py` (line 47), raising `ServerSelectionTimeoutError`. The dedicated Mongo instance on 27018 was also stopped | Started both existing Mongo instances; the unmodified activation check then passed |
| Demo interface remained disabled on the original Flask process | Port 5000 was running `run_app.py` without `--demo`, which deliberately disables demo operations | Restarted that catalogue-only Flask process with the existing `run_app.py --demo` launcher |

MySQL84 was already running. Both dedicated SQL accounts authenticated into
`movie_demo`; their views, procedures and restricted grants already existed.
The demo Mongo identity/role and collection were also already provisioned.
No new credentials, grants, schemas, collections or database setup were needed.

Both Mongo logs reported an unclean previous shutdown, then successful normal
startup/recovery. No fatal/error entries appeared in this recovery window.
The evidence does not establish why the earlier processes stopped. They are
ordinary user processes, not automatic-start Windows services.

The reported PowerShell errors treating `-ArgumentList` / `-WindowStyle` as
commands were a **subsequent failed restart attempt**, not evidence of bad
credentials or missing provisioning. The corrected invocation keeps the full
`Start-Process` command together. No persisted startup-script defect was found.

## Running services

| Component | Endpoint | State after recovery |
| --- | --- | --- |
| MySQL84 | `127.0.0.1:3306` | Existing service; catalogue and isolated `movie_demo` schema |
| Catalogue MongoDB | `127.0.0.1:27017` | Existing `movie_industry_db.movies`; PID 26992 |
| Demo MongoDB | `127.0.0.1:27018` | Existing authenticated `movie_demo.demo_profiles`; PID 25636 |
| Flask, demo mode | `127.0.0.1:5000` | `run_app.py --demo`; launcher PID 45328, Python child PID 40372 |

PIDs are a recovery-time snapshot and will change on restart. Mongo instances
retain their original loopback bindings, storage paths and authentication settings.
The demo sync user retains only `find`, `insert`, `update` on `demo_profiles`;
an unauthenticated read was rejected with Mongo error 13. The two process
identities passed the existing separation check. Older UI preview ports 5002/5004
are separate catalogue-only app instances; use **5000** for enabled Demo CRUD.

## Live verification

These checks used real HTTP requests, actual browser forms and the existing
restricted database accounts, with no mocks or replacement data stores.

- `/health`, MySQL search, Inception `/movies/27205`, filtering, rankings,
  analytics directory/all five report GET forms and Demo register returned 200.
- Search → Inception profile → Back to search results preserved the search URL,
  ordered results and displayed metadata. The real document title, overview,
  ratings, dates and production details rendered successfully.
- Read the existing acknowledged deletion record without changing it.
- Created temporary demo **5192946440950263783** through the normal browser form:
  MySQL revision 1 and acknowledged Mongo revision 1; exact rating `8.125` and
  budget `123456789` matched independent reads.
- Exercised the existing SQL transaction wrapper on that temporary record:
  an uncommitted procedure update was visible inside its transaction, invisible
  to a separate connection, and completely reverted after an intentional exception
  triggered rollback. Both title and revision stayed at their committed values.
- Browser edit committed revision 2 in both stores; a cleared date remained NULL,
  budget became `234567890`, and rating zero remained exact `0.000`.
- A stale browser edit returned 409 without replacing revision 2. Reusing the
  create reservation also returned 409. Invalid CSRF returned 403; invalid budget
  returned 400 with submitted values retained. No rejected operation changed the
  verified record state.
- Retry synchronisation acknowledged the already applied revision without
  advancing it. SQL/Mongo revision and displayed status agreed.
- Delete without confirmation returned 400; stale deletion returned 409. Normal
  checkbox-confirmed deletion committed and acknowledged revision **3**. The
  active SQL movie is gone; the SQL registry and Mongo deletion tombstone remain,
  with shared movie fields removed. **Do not remove these required tombstones.**
- The temporary ID was absent from both imported stores and ordinary catalogue
  search. Both catalogue counts stayed **1,499,494** (SQL exact count; Mongo
  collection metadata count). Full Inception SQL-row/document fingerprints and
  search output were unchanged, as were the pre-existing demo state/document.
  This is targeted isolation evidence, not an exhaustive hash of every movie.
- Live detail checks at 1440, 390 and 320px found no page overflow or axe WCAG
  A/AA violations. Browser JavaScript errors: **0**. Desktop/mobile screenshots
  were inspected. Flask logged expected 400/403/409 test responses and no 500/503
  or tracebacks after recovery.

**122 existing automated application tests also passed**, separately from the
live integration run:

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test_app*.py'
```

No artificial service outage, deadlock or lost-COMMIT reply was injected into
these persistent stores. Those failure paths retain their earlier test evidence.
Analytical queries were not resubmitted; their forms and existing automated
contracts were checked. No current connectivity/activation blocker remains.

## Repeatable PowerShell startup

Everything is already running after this recovery. The following block reuses
only the existing files and skips Mongo processes launched with these config paths.
It does not provision or repair a missing data directory. If it throws, inspect the
reported issue instead of creating/replacing storage or changing credentials.

Run from ordinary PowerShell:

```powershell
Set-Location -LiteralPath 'C:\UNI WORK\INF2003_MovieDB'
Get-Service -Name MySQL84
```

If MySQL84 is stopped, start that existing service from an elevated PowerShell:

```powershell
Start-Service -Name MySQL84
```

Start the two existing Mongo instances. On 17 November, Windows exposed the
populated directories under the Codex desktop package cache when PowerShell
could not see them at their original paths. The saved configs still named the
original paths. The block below selects the existing storage and passes its
actual data and log paths to MongoDB. It keeps the port, authorization and
loopback binding from each saved config.

```powershell
$mongoExe = Join-Path $env:LOCALAPPDATA 'Programs\INF2003-MongoDB\mongodb-win32-x86_64-windows-8.0.34\bin\mongod.exe'
$packageLocal = Join-Path $env:LOCALAPPDATA 'Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local'
$mongoTargets = @(
    @{ Folder = 'INF2003-MovieDB\mongodb'; Log = 'log\mongod.log'; Port = 27017 },
    @{ Folder = 'INF2003-demo-mongo-data'; Log = 'mongod.log'; Port = 27018 }
)
foreach ($target in $mongoTargets) {
    $folder = Join-Path $env:LOCALAPPDATA $target.Folder
    if (-not (Test-Path -LiteralPath $folder)) {
        $folder = Join-Path $packageLocal $target.Folder
    }
    $config = Join-Path $folder 'mongod.cfg'
    $data = Join-Path $folder 'db'
    $log = Join-Path $folder $target.Log
    foreach ($required in @($mongoExe, $config, (Join-Path $data 'WiredTiger'))) {
        if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Existing file missing: $required" }
    }
    $running = Get-CimInstance Win32_Process -Filter "Name = 'mongod.exe'" | Where-Object { $_.CommandLine -like ('*' + $config + '*') }
    if ($running) { Write-Host "Already running: $config"; continue }
    if (Get-NetTCPConnection -LocalPort $target.Port -State Listen -ErrorAction SilentlyContinue) {
        throw "Port $($target.Port) is occupied. Check the existing listener before starting MongoDB."
    }
    Start-Process -FilePath $mongoExe -ArgumentList @('--config', ('"' + $config + '"'), '--dbpath', ('"' + $data + '"'), '--logpath', ('"' + $log + '"')) -WindowStyle Hidden
}
```

Paste the whole block. In particular, **do not run `-ArgumentList` or `-WindowStyle`
on separate lines as commands**. Do not launch another server against a data
directory already in use. A running process is not proof of health; verify the
actual connections and existing activation checks after startup:

```powershell
& '.\.venv\Scripts\python.exe' -c "from app import create_app; from app.demo_setup import activate_demo; a=create_app(); activate_demo(a); print('Catalogue and demo activation checks passed.')"
```

This preflight is read-only. If it fails immediately after starting Mongo, let
startup finish and retry; if it still fails, inspect the existing logs/configuration.
Do not rerun first-time provisioning instructions.

Stop an older Flask listener in its own terminal with Ctrl+C before launching
another instance. Then, from the repository root:

```powershell
& '.\.venv\Scripts\python.exe' run_app.py --demo
```

For a hidden Flask instance, identify the current listener with
`Get-NetTCPConnection -LocalPort 5000 -State Listen` and inspect its owning
process and command line before replacing it. The PIDs above describe the
13 November run. An occupied port causes the launcher to exit. Normal
`run_app.py` shows the editing-unavailable screen.

Open <http://127.0.0.1:5000/health>,
<http://127.0.0.1:5000/movies?q=Inception> and
<http://127.0.0.1:5000/demo-movies>. There are no active temporary test movies;
the register retains the existing and recovery-test deletion records.

The log paths below use the original storage root. For the package-cache
layout, replace `%LOCALAPPDATA%` with the value of `$packageLocal`.

- `%LOCALAPPDATA%\INF2003-MovieDB\mongodb\log\mongod.log`
- `%LOCALAPPDATA%\INF2003-demo-mongo-data\mongod.log`

The 13 November hidden Flask stdout/stderr logs and temporary verification artifacts
are under `%TEMP%\moviedb-integration-recovery`. That directory contains
`live-results.json`, `baseline.json`, browser screenshots, `db_probe.py` and
`live-workflow.cjs`. The browser script is a write test, not a startup command;
do not rerun it merely to start the application. Temporary artifacts may be
removed by OS cleanup.

## Files and scope

Only documentation changed in this recovery: this file, `project_status.md`,
and short pointers in `mongodb_setup.md` / `stage4d4_separate_demo.md`.
Pre/post file hashes confirm the application, templates, CSS/JS, SQL and Mongo
model definitions, launcher, `.env` and both Mongo configurations are unchanged.
No import, schema/grant/credential change, service installation, commit or push
occurred. UI-2 through UI-5 remain intact. Stop here; **do not begin Stage 4E**.
