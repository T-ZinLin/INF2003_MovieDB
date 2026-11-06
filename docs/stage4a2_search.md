# Stage 4A-2: Functional MySQL movie search

Completed 4 November 2026. The existing Flask/Jinja2/Bootstrap application now has
a read-only title-prefix search at `/movies?q=Star`, linked from the homepage and
navigation. Stage 4A-3, MongoDB profiles, dashboards and CRUD remain out of scope.

**Historical milestone:** [Stage 4A-3](stage4a3_profiles.md) subsequently added title
links to MongoDB profiles. The search query, ordering, limits and validation below
remain unchanged.

## Implementation and preservation

`app/movies.py` adapts the SELECT from `sql/queries/movie_title_prefix.sql` into
a driver query. The Stage 2 script itself is unchanged and is never executed by
the application. There is no shell invocation, import or schema setup in a request.

- Pattern and limit are bound separately through `cursor.execute(sql, params)`.
  Escape `=` first as `==`, then `%` as `=%` and `_` as `=_`; append one `%` for
  prefix matching. Backslashes and quotes remain ordinary bound text.
- Preserve `m.title LIKE ... ESCAPE '='`, the existing column collation and
  `ORDER BY m.title ASC, m.movie_id ASC`. No case conversion, Unicode normalization,
  explicit COLLATE, Python reordering or new index is introduced. Literal search
  means LIKE wildcard characters are escaped, not that matching is binary.
- Use the same six-field projection as Stage 2. The UI presents title, original
  TMDB ID, release date, rating and votes. Popularity is not displayed in this stage.
- Results are fixed at 20; a URL `limit` parameter cannot increase this cap.
  There is no total-count query or pagination. At the cap, users are prompted to
  enter a longer prefix without claiming that more results necessarily exist.
- Prefixes over 500 Python characters (the title column's maximum length) receive
  HTTP 400 before any connection. The HTML input also has `maxlength=500`.
  Empty/whitespace-only input returns an initial prompt without querying. Nonblank
  input is preserved exactly, including surrounding spaces.
- Reuse `get_mysql()` and request teardown unchanged. A dictionary cursor is closed
  on success or failure. A per-query `MAX_EXECUTION_TIME(2000)` SELECT hint bounds
  server execution; the existing driver connection/read/write timeouts remain.
  No server/global configuration is changed.
- Missing configuration, authentication, permission, connection and query failures
  render a sanitized HTTP 503 page. Query deadlines/read timeouts suggest narrowing
  the prefix. Raw exceptions and credentials are never shown or logged. Empty
  results are distinguished from errors; the homepage remains independent.
- Jinja autoescaping protects titles and reflected search text. Original integer
  IDs and decimal ratings are rendered directly without float/JavaScript conversion.
  Dates use ISO format; missing fields show “Not available”; zero remains zero.
  There are no links to unimplemented movie-detail routes.

References: [Connector/Python bound parameters](https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlcursor-execute.html)
and [MySQL SELECT execution-time hints](https://dev.mysql.com/doc/refman/8.4/en/optimizer-hints.html#optimizer-hints-execution-time).

## Files and dependencies

Added `app/movies.py`, `app/templates/movies.html`, `tests/test_app_search.py` and
this guide. Updated `app/routes.py`, the existing base/home templates and CSS,
`README.md`, `docs/project_status.md` and the Stage 4A-1 guide's historical-status
note. Existing configuration and connection code are unchanged. No dependencies
were added, reinstalled or upgraded. Pre-existing uncommitted work was retained,
including the unmodified `docs/stage4_handoff.md`.

## Startup and use

Reuse the PowerShell session with `MYSQL_USER` and `MYSQL_PASSWORD` already set.
If Flask is running with reload disabled, stop it with Ctrl+C in that window and
restart there so it inherits the same environment:

```powershell
Set-Location -LiteralPath 'C:\UNI WORK\INF2003_MovieDB'
& '.\.venv\Scripts\python.exe' -m flask --app app --no-debug run --host 127.0.0.1 --port 5000 --no-reload
```

Open <http://127.0.0.1:5000/movies>. Configuration remains environment-only;
`.env` files are not automatically loaded. See the
[Stage 4A-1 setup guide](stage4a1_application.md) if creating a fresh shell.
Do not leave a second verification server occupying port 5000. For this stage,
the user restarted their authenticated server and it was reused for verification;
no competing server was launched and credentials were not copied into the agent.

## Focused verification

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test_app*.py' -v
```

**26 tests passed:** the original 12 foundation tests plus 14 search tests. Coverage
includes the exact Stage 2 SELECT contract (excluding driver placeholders and the
execution deadline), special-character/injection-shaped input binding, blank input,
500/501-character boundaries, fixed limits, empty results, large IDs, exact decimals,
dates/nulls/zeros, HTML escaping, error redaction, timeouts, resource cleanup and
write-method rejection. These tests use mocked drivers and no database fixtures.

Live HTTP verification against the user's restarted server succeeded:

| Check | Observed result |
| --- | --- |
| `/health` | 200; MySQL `SELECT 1` and MongoDB ping passed |
| Empty / whitespace-only prefix | 200; initial prompt, no result rows |
| `Star` and `star` | 20 rows each; identical ordered IDs |
| `Inception` | 7 rows, including TMDB ID 27205, date 2010-07-15, rating 8.364, 34,495 votes |
| Literal `%` | 1 row, title `%8` |
| Literal `_` | 20 rows with underscore prefixes |
| Literal backslash | 2 rows with backslash prefixes |
| `=` | 20 rows, including Unicode-equivalent leading characters under the existing collation |
| `=LOVE` and fullwidth `＝LOVE` | 15 rows each; identical ordered IDs |
| Injection-shaped text `' OR 1=1 --` and a deliberately unmatched title | 200; no matches |
| 501-character input | 400 with validation guidance |
| POST `/movies` | 405 |
| Homepage | 200 with working search navigation |

An initial diagnostic assertion using Python's byte-exact `startswith('=')`
rejected Unicode-equivalent titles. Inspection showed existing MySQL collation
behaviour, not an escaping defect; the application was left unchanged. The paired
ASCII/fullwidth search confirmed identical ordered IDs. No binary matching policy
was substituted for the required MySQL semantics.

Desktop and 390px mobile views were inspected. Form submission, empty-result
feedback, real movie metadata and wrapping worked without horizontal overflow.
Database-unavailable and timeout paths were verified with mocked failures rather
than interrupting working database services or changing account privileges.

No movie records, schema objects, accounts, privileges or indexes were modified.
No ETL/import, historical full test suite, broad count/audit, cross-database
comparison, commit or push was run. The current app server remains owned by the
user's PowerShell session. No Stage 4A-2 blocker remains.
