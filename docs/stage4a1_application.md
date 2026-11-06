# Stage 4A-1: Flask application foundation

Completed on 4 November 2026 (Singapore), following implementation and checks
across 3–4 November. Stage 4A-2 has not started.

**Historical milestone:** Stage 4A-2 subsequently added
[functional MySQL movie search](stage4a2_search.md). Both databases were verified
through the user's authenticated Flask server. The missing-credentials result
below describes the original Stage 4A-1 verification, not current connectivity.

## Repository findings

The repository initially contained completed ETL, MySQL and MongoDB work, with no
web application or dependency manifest. The existing `.venv` had Python 3.12.10,
PyMongo 4.19.0 and dnspython 2.9.1. Git HEAD was `91346b6`, the completed Stage 3
commit. The only pre-existing uncommitted file was `docs/stage4_handoff.md`; it was
preserved byte-for-byte. No `AGENTS.md` was found.

The handoff's stack-selection section predates the approved Flask/Jinja2/Bootstrap
architecture. The previous project-status closeout also described Stage 3 as
awaiting commit, although Git already contained it. Historical setup documents
describe empty databases at their milestone; the current handoff describes the
populated deployment. This stage did not repeat counts, imports or schema checks.

## Start from Windows PowerShell

```powershell
Set-Location -LiteralPath 'C:\UNI WORK\INF2003_MovieDB'
# The existing .venv is reused. This does not request dependency upgrades.
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' -m flask --app app --no-debug run --host 127.0.0.1 --port 5000 --no-reload
```

Open <http://127.0.0.1:5000/>. Stop Flask with Ctrl+C. The homepage works without
either database. Visit `/health` explicitly to run the connection probes.
Bootstrap 5.3.8 CSS comes from jsDelivr with subresource integrity; an internet
connection is needed for Bootstrap styling. Custom CSS is served locally. No
Bootstrap JavaScript, frontend build tooling or Chart.js is needed at this stage.

## Configure database access

The application reads only named **process environment variables**, at application
creation. `.env.example` documents their names; `.env` files are **not automatically
loaded**, and no dotenv dependency is installed. Set variables in the same
PowerShell session before starting Flask. Restart Flask after changing settings.
Do not put real credentials in the example file or paste them into this chat.

| Variable | Default |
| --- | --- |
| `MYSQL_HOST` | `127.0.0.1` |
| `MYSQL_PORT` | `3306` |
| `MYSQL_DATABASE` | `movie_industry_db` |
| `MYSQL_USER` | Empty; required for the MySQL check |
| `MYSQL_PASSWORD` | Empty; required for the MySQL check |
| `MONGODB_URI` | `mongodb://127.0.0.1:27017/?directConnection=true` |
| `MONGODB_DATABASE` | `movie_industry_db` |

Supply an existing authorised account locally using PowerShell's credential
prompt, which avoids putting a literal password in shell history:

```powershell
$mysqlCredential = Get-Credential -Message 'Existing MySQL application credentials'
$env:MYSQL_USER = $mysqlCredential.UserName
$env:MYSQL_PASSWORD = $mysqlCredential.GetNetworkCredential().Password
Remove-Variable mysqlCredential
# Start Flask with the command above in this same session.
```

The password is necessarily available to the Python process through its
environment. After stopping Flask, remove it from the shell when finished:

```powershell
Remove-Item Env:MYSQL_PASSWORD -ErrorAction SilentlyContinue
Remove-Item Env:MYSQL_USER -ErrorAction SilentlyContinue
```

`movie_stage1b` is a MySQL CLI login path, not Python connector configuration.
The app does not inspect login files, infer a username, create users or change
privileges. An account with appropriate existing read access is needed for future
search work. If no application account exists, arranging one is a separate user
decision; no account-management commands are included here.

`MySQL84` was running during verification. MongoDB was stopped and was restarted
using the documented `mongod.exe --config` command and existing storage. It is a
user process, not a Windows service. After reboot/logoff, follow
[MongoDB startup instructions](mongodb_setup.md#start-connect-and-stop); check first
and do not launch a second process against the same storage. Flask does not start
database services automatically.

## Structure and lifecycle

- `app/__init__.py`: application factory; no connection at import or startup.
- `app/config.py`: explicit environment settings and local defaults.
- `app/db.py`: driver accessors, cleanup and sanitized health results.
- `app/routes.py`: homepage and health blueprint.
- `app/templates/`: shared Jinja2 layout, homepage and health page.
- `app/static/app.css`: small responsive visual layer over Bootstrap.
- `requirements.txt`: Flask 3.1.3, mysql-connector-python 9.7.0 and existing
  PyMongo 4.19.0.
- `.env.example`: configuration reference with empty credential placeholders.
- `tests/test_app.py`: focused, mocked application tests; no database fixtures.
- `README.md`, this guide and `docs/project_status.md`: entrypoint and status.

MySQL connects lazily once per Flask application context (normally one request),
reuses that connection within the context and closes it during teardown, including
error paths. No idle pool is created at startup. Autocommit and LOCAL INFILE are
disabled; no commit is issued. Request-scoped connections keep this small foundation
simple; cross-request SQL pooling can be considered if measured traffic warrants it.

MongoDB uses one lazily created, thread-safe pooled client per application/process,
with a five-connection maximum pool. A lock protects initial creation. It survives
request teardown and closes at normal process exit; tests or an embedding host can
call `app.extensions['mongodb'].close()` explicitly. Create the app in each worker
if introducing multiple server processes later.

Connect/read/write waits are bounded to three seconds where supported. MongoDB
also has a three-second operation deadline. Both probes run sequentially and
independently. The MySQL probe executes only `SELECT 1`; MongoDB executes only
`ping` against the configured database. Ping does not prove that a collection or
even the named database exists. Neither probe verifies access to future movie
queries. These are read-only operations, not a database-enforced privilege policy.

`/health` returns 200 when both pass, otherwise 503 with individual actionable
messages and `Cache-Control: no-store`. Credentials, URI values and raw driver
exceptions are never returned or logged by these handlers. `/` does not access a
database. Both routes accept GET/HEAD (plus Flask's automatic OPTIONS); mutations
return 405. There is no search, dashboard, CRUD, authentication or synchronization.

Lifecycle references: [Flask application context](https://flask.palletsprojects.com/en/stable/appcontext/),
[MySQL connection options](https://dev.mysql.com/doc/connectors/en/connector-python-connectargs.html),
[MongoClient pooling and cleanup](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/connect/mongoclient/),
[Bootstrap CDN and integrity](https://getbootstrap.com/docs/5.3/getting-started/introduction/).

## Verification and boundary

Run only the new focused tests for this stage:

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_app.py -v
& '.\.venv\Scripts\python.exe' -m pip check
& '.\.venv\Scripts\python.exe' -m flask --app app routes
```

Actual results across 3–4 November 2026:

- 12 focused tests passed: environment configuration, connection-free homepage,
  independent health checks, credential/error redaction, invalid configuration,
  cursor/connection cleanup including failures, MongoDB client reuse, and rejection
  of write methods. These use mocked drivers and do not establish live SQL access.
- Dependency consistency passed. PyMongo 4.19.0, dnspython 2.9.1 and pip 25.0.1
  were retained. Added Flask 3.1.3 and mysql-connector-python 9.7.0; Flask installed
  its normal dependencies (Blinker, Click, ItsDangerous, Jinja2, MarkupSafe, Werkzeug).
- Factory/import, route discovery and actual localhost Flask startup succeeded.
  Live HTTP `/` returned 200; `/health` returned 503 with a MySQL configuration
  message and a successful MongoDB ping. Static CSS returned 200.
- MongoDB ping failed while stopped, then passed after restarting the existing
  local process. No collection or index operation was issued.
- MySQL Python connectivity **not verified**: no `MYSQL_USER` or `MYSQL_PASSWORD`
  was supplied. The running service alone does not establish authenticated access.
- Homepage and health page were inspected in the browser at desktop and narrow
  widths. Both pages fit a 390px viewport without horizontal overflow; narrow
  layouts stack the panels. Homepage/status navigation worked.

Only the app's harmless probes accessed the databases. No historical test suite,
ETL, data preparation, import, SQL query/analytics script, schema creation, data
write, account change or index operation was run. No records or schema objects
were modified by this work. This is an operation-scope statement, not a fresh
full-database audit. Existing SQL/MongoDB/ETL files were unchanged. Existing ignore
rules already protect credentials, `.venv`, caches and generated data; `.gitignore`
needed no change. No commit or push was performed.

Before Stage 4A-2, provide MySQL application credentials locally and verify the
MySQL health check. Permissions for the eventual search queries will need their
own validation when that stage is authorised. No other foundation blocker is known.
