# Project status — 17 November 2026

## Stage 4E-3 — final report and user manual prepared for review

The [report draft](final_report_draft.md) documents the completed database
design, comparison and verification. It includes an architecture diagram, ERD,
evidence tables and a ten-page allocation. The [user manual](user_manual.md)
covers Windows setup, both launch modes, all five reports, CRUD and recovery.
The official brief was reviewed. The team still needs the XSite template, final
cover details and a pagination check after export. This documentation stage
reuses the 160-test verification from Stage 4E-2.

## Stage 4E-2 complete — final integration and regression testing

All 160 Python tests passed with zero skips, including 123 application tests.
The Node index checks and four disposable native integration harnesses passed.
Live discovery, profiles, all five dashboards and demo CRUD passed against the
existing stores. Both catalogues retained 1,499,494 movies. The temporary demo
record ended at acknowledged deletion revision 3, with zero active demo movies.
The Mongo startup runbook now covers the Windows package-cache paths. Shared
navigation link names were corrected and the accessibility checks passed.
**Ready for documentation and presentation.** See the [verification report](stage4e2_final_verification.md)
for evidence and pre-presentation checks.

## Stage 4E-1 complete — SQL vs NoSQL comparison and evidence

The [technical comparison](sql_vs_nosql_comparison.md) explains the actual division
of responsibilities: MySQL discovery/analytics and authoritative demo transactions,
MongoDB embedded profiles and versioned demo projections. It includes five evidence
examples, a report-ready summary, five presentation findings and explicit consistency
and measurement limits. Standalone Mongo queries/pipelines are distinguished from
the SQL-backed web dashboards; historical proposals are distinguished from deployment.

New [read-only evidence](stage4e1_readonly_evidence.json) confirms nine catalogue
tables, five views, 25 SQL indexes, the strict Mongo validator and four Mongo indexes.
Inception's four association arrays match SQL joins; equivalent top-rated queries
match all 20 rows and projected values/order. Planner-only inspection and a read of
the existing revision-3 demo tombstone also passed. Historical timing logs/methods
were reviewed without rerunning full-catalogue benchmarks. No cross-engine speed
ranking is supported by their differing methods/cache settings.

Application, UI, schemas, query sources, indexes, configuration and data were not
changed. Only this status, the comparison and its evidence JSON were written;
references/JSON and unchanged implementation hashes were checked. The preceding
recovery's 122 passing tests remain historical evidence, not a new test run here.
No commit or push. **Stop after Stage 4E-1; Stage 4E-2, 4E-3 and 4E-4 have not begun.**

## Live integration recovered — existing stores verified

Both stopped MongoDB processes were restarted using their existing configurations
and populated storage. MySQL84 and the approved demo schemas/accounts/grants were
already available. The first demo activation failure was the catalogue Mongo
`hello` timeout; the separate authenticated demo Mongo process was also stopped.
No provisioning or credential changes were needed. The port-5000 Flask instance
was restarted with the existing `run_app.py --demo` mode.

Live health/search/Inception profile and Demo CRUD now work. A real browser
create/update/delete cycle verified revisions 1/2/3, SQL transaction isolation
and rollback, exact Mongo values, CSRF/validation, stale edit/delete rejection,
retry acknowledgement and permanent deletion tombstones. The temporary movie
was deleted normally. Existing demo state and checked catalogue data were
unchanged; both catalogue counts remain 1,499,494. All 122 automated tests passed.
No browser JavaScript errors or unexpected Flask failures remained.

Use <http://127.0.0.1:5000/> and <http://127.0.0.1:5000/demo-movies>.
The [recovery runbook](live_integration_recovery.md) records causes, live evidence,
service ports, exact PowerShell startup commands and the distinction between
runtime recovery and the earlier UI fixture checks. It supersedes the UI-5
availability limitations below. Application/frontend/configuration files were
unchanged; only documentation was updated. No commit or push. **Stop after
integration recovery; Stage 4E has not begun.**

## UI-5 complete — Demo CRUD and final UI review ready for approval

The demonstration workspace now has a semantic movie register, explicit record
and revision actions, grouped create/edit forms, source/profile detail panels,
clear deletion confirmation and consistent recovery/disabled states. MySQL saves,
MongoDB acknowledgements and profile verification remain distinct. The imported
catalogue and demonstration stores retain their existing separation.

All 122 application tests passed. Twenty-nine isolated fixture states passed 145
layout checks from 320–1440px, with no automated accessibility violations or
browser JavaScript errors. Keyboard scrolling, mobile navigation, native form
validation and no-JavaScript behaviour were checked. Desktop/mobile regression
comparisons confirm UI-2, UI-3 and UI-4 remain visually unchanged. New CSS is scoped
to Demo CRUD; no backend, data, infrastructure or credentials were changed.

The existing read-only demo activation check still refuses activation. Live CRUD
was therefore not exercised; enabled screens used the existing safe mock fixtures.
The live catalogue profile currently returns HTTP 503, so populated profile review
also used an existing fixture. Analytics regression used saved UI-4 live results.
These current limitations supersede earlier successful availability checks.
See the [UI-5 handoff](ui5_review.md) for changed files, evidence and review steps.
No commit or push was made. **Stop after UI-5, pending visual review. Stage 4E and
final submission preparation have not begun.**

## UI-4 complete and visually approved — analytics redesign

The analytics directory and all five reports now follow the approved Cinematic
Editorial design. Shared report navigation, parameter panels, readable charts,
exact-result tables and initial/empty/error states preserve the existing
on-demand workflow. Chart changes affect presentation only; numerical precision,
series mappings, calculations, query parameters and deadlines remain unchanged.

All 122 application tests passed. All five live report submissions matched
their pre-redesign table values, ordering and chart payloads. Responsive checks
covered 32 states from 320–1440px, with no automated accessibility violations
or browser JavaScript errors. Tables remained usable with missing/failed charts
and with JavaScript disabled. UI-2/UI-3 screenshots remained unchanged.
See the [UI-4 handoff](ui4_review.md) for files, verification and review commands.
No commit or push was made. The user visually approved UI-4 and authorised UI-5;
the latest review status is recorded above.

The MongoDB catalogue was restarted separately at the user's request between
UI-3 and UI-4; application health and the Inception profile returned HTTP 200.
UI-4 made no database infrastructure or credential changes.

## UI-3 complete and visually approved — movie discovery and profiles

Search and genre/date filtering now share compact, aligned metadata rows and
clear initial/empty/error states. Rankings have a comparison-focused table with
release information and TMDB identities. Profiles prioritise the title, story
and audience ratings, followed by reported finances, production relationships
and expandable source provenance. The approved UI-2 homepage and navigation
remain visually unchanged.

All 122 existing application tests passed. Live MySQL comparisons preserved
every ordered ID, title, profile URL and displayed value across search, filters
and both rankings. Desktop/mobile checks, automated accessibility checks and
19 isolated fixture states passed. Live MongoDB profiles remain unavailable;
profile layouts were verified with safe fixtures without infrastructure changes.
See the [UI-3 handoff](ui3_review.md) for files, evidence and launch instructions.
No commit or push was made. The user visually approved UI-3 and authorised UI-4;
the latest UI-4 review status is recorded above.

## UI-2 complete and visually approved — global theme, navigation and homepage

The shared frontend now uses the Cinematic Editorial palette, serif headings,
burgundy actions and dark surfaces. The MovieDB navigation preserves all six
destinations, adds a keyboard-accessible mobile menu and retains active section
states on profiles. The redesigned homepage combines a film-reel illustration,
discovery links, industry research and the demonstration workspace. Existing
pages receive shared styling only; chart changes are presentation-only.

All 122 focused application tests passed. Desktop/mobile browser checks covered
navigation, discovery, analytics and isolated profile/CRUD fixtures. MySQL
workflows and one live genre report worked; MongoDB profiles were unavailable
and demo activation was refused by existing provisioning checks. Infrastructure
was left unchanged. See the [UI-2 handoff](ui2_review.md) for evidence and launch
instructions. No commit or push was made. The user visually approved UI-2 and
authorised UI-3; the latest UI-3 review status is recorded above.

## Stage 4D closed — persistent local integration verified

The approved `movie_demo` SQL schema, locked definer, restricted writer and sync
logins are installed. The dedicated MongoDB instance uses authorization on
`127.0.0.1:27018` with a strict `movie_demo.demo_profiles` validator and the
collection-scoped `demoProjector` role. Its data is under
`%LOCALAPPDATA%\INF2003-demo-mongo-data\db`; its configuration is the adjacent
`mongod.cfg` in the parent directory. The three application credentials are in the
ACL-restricted, Git-ignored `.env`. The separate Mongo administrator credential is
stored with Windows user encryption at `%LOCALAPPDATA%\INF2003-demo-credentials\mongo-admin.xml`.

With both Mongo processes and MySQL84 running, start Flask using
`& '.\.venv\Scripts\python.exe' run_app.py --demo` and open
<http://127.0.0.1:5000/demo-movies>. After a Windows restart, start each missing
Mongo process with the installed `mongod.exe --config` and its own configuration:
`%LOCALAPPDATA%\INF2003-MovieDB\mongodb\mongod.cfg` for the catalogue,
`%LOCALAPPDATA%\INF2003-demo-mongo-data\mongod.cfg` for the demo.

The single synthetic ID `6364164430129480604` synchronised at revisions 1
(create), 2 (edit) and 3 (delete). Its active row was removed and its permanent
tombstone and acknowledgement survived a Flask restart. The same application
served Inception search/profile 27205, all five analytics forms and the 2019
Action report (1,497 releases). Imported catalogue recovery remains unverified
under the approved local-demo exception. The imported Mongo instance retains
its existing loopback-only, unauthenticated configuration.

## Stage 4D-4 ready for controlled activation after provisioning approval

The Flask application supports a separate MySQL demo schema and an authenticated,
dedicated MongoDB instance. Native verification used synthetic catalogues and
confirmed ID collision rejection, restricted writes, outage recovery, persistent
tombstones and identical results for all five reports. The default launcher serves
the read-only catalogue. See the [setup and verification guide](stage4d4_separate_demo.md).

## Stage 4D-3 ready for review — local demo movie interface

The dedicated Flask workflow passed native create, read, edit, delete and
recovery verification in disposable MySQL 8.4.13 and MongoDB 8.0.34. All 121
focused application tests passed. Normal startup keeps writes disabled.
See the [demo instructions, verification and remaining deployment gates](stage4d3_demo_ui.md).

## Stage 4D-2 ready for review — demo synchronisation and recovery

The private reconciler projects committed demo revisions into a separate Mongo collection
and acknowledges them through a restricted SQL procedure. Disposable MySQL 8.4.13 and
MongoDB 8.0.34 verified outage recovery, failed acknowledgements, stale updates after
deletion, exact BSON values and metadata preservation. All 111 focused app tests passed.
The [verification report and deployment checklist](stage4d2_demo_sync.md) cover the
imported-only catalogue policy, expected query-plan impact and outstanding DBA checks.
Deployment and public CRUD remain pending.

## Stage 4D-1 verified on disposable MySQL 8.4.13

The [CRUD design](stage4d1_movie_crud.md) defines demo ownership, supported
fields, revision checks and recovery after a partial cross-database write.
`app/demo_movies.py` implements explicit transactions using an injected connection.
The [revised SQL proposal](../sql/proposals/stage4d1_demo_movies.sql) restricts
the writer to a read view and one definer procedure. Native tests reproduced a
registry bypass in the earlier grants and verified the correction, FK and
constraint rollback, competing revisions, deadlock, timeout and lost COMMIT reply.
All 105 focused application tests passed. See the [verification report](stage4d1_database_verification.md)
for the disposable environment, catalogue impact and deployment gates.
Live migration, writer provisioning and Mongo projection remain pending.

## Stage 4C-3 complete — production countries and spoken languages

The main Analytics link opens `/analytics/reports`, a database-free directory of
all five reports. The original genre URL and form remain available at `/analytics`.
The new country and language forms each run one read-only query on submission.
Each horizontal bar counts movies linked to a stored label. A movie may count
in several groups. The table gives the label, ID, association count, dated and
undated counts, known popularity count and exact average popularity. Neither
original view applies a rating or vote filter.

The SQL references are `production_country_analysis.sql` over `v_country_analytics`
and `spoken_language_analysis.sql` over `v_spoken_language_analytics`. Both take
only a result limit (5). Historical runs of the broad views hit a 30-second cap.
The web queries implement the same calculations over the base tables. They rank
all labels by junction count descending, then ID ascending, before computing
details for the top five. Foreign keys guarantee a movie for every link. Left
joins retain unlinked labels, zero counts and NULL averages. Counting linked
movies with a NULL release date gives the undated count, with the rest dated.
MySQL's estimated plans show a scan of the existing popularity index and
lookups in the existing release-date index. Association ranking and the popularity
scan still grow with the catalogue. The server deadline is 10 seconds and the
cursor read timeout is 11 seconds.

| Live report (limit 5) | First label | Associations | Browser click to result |
| --- | --- | ---: | ---: |
| Production country | United States of America | 220,793 | 4.74 s |
| Spoken language | English | 322,032 | 4.72 s |

One live execution per family matched all seven fields and the order of all
five rows in the original SQL output saved in `data/audit/stage2b_verify.log`.
These are single observations. The comparison used archived reference results
to avoid rerunning the two broad views. The language chart fit at 390px, with
the exact table scrolling inside its region.

All **97 focused app tests** passed. New fixtures also execute the original
view and optimized query side by side for ties, multiple associations, unlinked
labels, unknown values and zero popularity. All five reports are ready for review
and Stage 4C can close.

Files added: `app/templates/_analytics_reports.html`, `app/templates/analytics_index.html`,
`app/templates/analytics_associations.html` and `tests/test_app_associations.py`.
Files updated: `app/analytics.py`, `app/routes.py`, `app/static/analytics_counts.js`,
`app/templates/_analytics_nav.html`, `app/templates/base.html`, `README.md`
and this status record.

## Stage 4C-2 complete — company and financial analytics

The analytics navigation now offers Genre Trends, Company Analytics and Financial
Analytics. Each aggregate runs on form submission. The company report uses the
optimized count-first SELECT from `sql/queries/company_comparisons.sql` with
minimum count 1 and limit 5. It ranks accepted associations by count descending
and company ID ascending. Rating aggregates require a known rating and at least
100 votes. The BBC label ranked first in the live check with 3,603 associations.

The financial report uses `sql/queries/financial_year_analysis.sql` against
`v_financial_year_analytics`. Its default is 2018 through 2020. Ranges include
the start year, exclude the end year and span at most 20 years. The chart counts
known budgets and revenues independently. Tables preserve exact reported amounts,
SQL NULLs and the view's positive-pair differences and mean per-movie ROI ratio.
The source leaves currency unspecified. The existing genre label also follows the
range contract: 2010 through 2020 includes 11 years and excludes 2021.

| Live read-only check | Rows × columns | Browser click to result | Stage 2 SELECT and fetch |
| --- | --- | --- | --- |
| Top five companies | 5 × 11 | 2.67 s | 2.22 s |
| Financial years 2018–2020 | 3 × 16 | 6.65 s | 6.30 s |

Every displayed value and row order matched the respective Stage 2 SELECT with
identical parameters. These are single observations. Aggregation time can vary
with the data and server load. Both queries retain the 10-second execution cap
and 11-second cursor read timeout. Both database health checks passed.

All **93 focused application tests** passed, including eight new tests. The live
financial chart fit a 390px mobile viewport, with wider tables scrolling inside
their containers. Both report scripts retained the table fallback when Chart.js
was missing or failed to initialize.

Changed files (relative to the project root):

- `app/analytics.py`, `app/routes.py` and `app/static/app.css`
- `app/templates/analytics.html` and new `analytics_comparisons.html`,
  `_analytics_nav.html`, `_analytics_years.html` and `_analytics_chart.html` in the same directory
- `app/static/genre_year.js` renamed and extended as `app/static/analytics_counts.js`
- New `tests/test_app_company_financial.py`, plus `README.md` and this status record

## Stage 4C-1 complete — genre/year analytics

`GET /analytics` loads genre choices. Submitting the form runs the SELECT from
`sql/queries/genre_trends.sql` against `v_genre_year_analytics`, binding the
exact genre name, inclusive start year, exclusive end year and limit of 20.
A 20-year maximum fits every possible group for the selected genre. The range
excludes the view's NULL-year bucket. SQL orders observed groups by year then ID.
The view supplies counts and averages, including known popularity and known
ratings from movies with at least 100 votes. NULL averages display as unavailable.

Chart.js 4.5.1 is served locally on results pages. Its bar chart receives only
the returned years and integer counts via Jinja JSON. The accessible HTML table
retains exact decimal values and remains usable with scripting disabled. The
local bundle and MIT license came from the integrity-verified npm distribution.
The integration uses the [Chart.js script-tag build](https://www.chartjs.org/docs/latest/getting-started/integration.html).

All **85 focused tests** passed (78 previous and seven analytics tests). The live
Action dashboard for 2010 through 2020 displayed 11 groups in 3.47 seconds from
click to browser result. All eight columns and the order matched an independent
Stage 2 reference SELECT, which took 3.08 seconds to execute and fetch.
The mobile chart fit at 390px and the table scrolled within the page. Both
database health checks passed. These timings describe single runs. Output limits
bound the returned groups, while underlying join and grouping costs vary by genre.
The server execution cap is 10 seconds and the cursor read timeout is 11 seconds.

Added `app/analytics.py`, `app/templates/analytics.html`, `app/static/genre_year.js`,
`app/static/vendor/chartjs-4.5.1/` (bundle and license), and
`tests/test_app_analytics.py`. Updated `app/routes.py`, `app/presentation.py`,
`app/templates/base.html`, `app/static/app.css`, the README and this status record.
Stage 4C-1 is ready for review.

## Stage 4B-3 complete — discovery integration

The homepage offers title search, genre/date filtering, Top Rated and Highest
Revenue directly. The main navigation highlights the active discovery page.
Connection status is available from the footer and from service errors. A
shared error notice gives filter users a route back to usable genre choices;
an empty lookup offers title search. Search and filter results use the same
vote-count formatting as rankings. This stage changed presentation only.

All **78 focused application tests passed**, including the prior database
contract coverage and a new empty-genre recovery check. Live browser journeys
from the homepage through each discovery mode to a profile and back restored
the exact ordered IDs and query parameters. The Inception title search had seven
matches, the one-day Action filter had two, and both rankings had twenty.
Browser Back/Forward worked and the homepage fit a 390px mobile viewport.
Live checks covered empty search results, invalid search/filter inputs, invalid
and missing profiles, and both database health probes. Database outage behavior
was exercised with test doubles. Stage 4B is ready for closeout.

Changed templates: `base.html`, `index.html`, `movies.html`, `movie_filters.html`,
`rankings.html`, `_movie_results.html`. Added `_discovery_error.html` and removed
the redundant `_discovery_nav.html`. Also updated `app/static/app.css`,
`tests/test_app.py`, `tests/test_app_filters.py` and this status record.

## Stage 4B-2 complete — movie rankings

`/rankings` serves one of two read-only MySQL lists. Top Rated binds a rating
floor of 0.000, a minimum of 100 votes and a limit of 20. Ties use vote count
descending and then TMDB ID ascending. Highest Revenue requires positive revenue
and sorts by revenue then ID, both descending, with the same limit. The original
Stage 2 SELECTs provide the projections and NULL handling. Profiles preserve
the ranking in their return link.

All 77 focused tests passed, including 10 ranking tests. Live checks matched
every projected field and the order of all 20 rows in each original SQL query.
Plain EXPLAIN showed the optimizer selecting `idx_movie_rating_votes_id` and
`idx_movie_revenue` respectively. The first movie from each list opened its
MongoDB profile. The narrow-screen revenue table fit the viewport. Both health
probes and the existing title and genre/date searches passed after a local restart.

Added `app/rankings.py`, `app/templates/rankings.html` and
`tests/test_app_rankings.py`. Updated `app/routes.py`, navigation in `base.html`,
the back links in `movie_profile.html` and `profile_error.html`, `app/static/app.css`,
the README and this status. Stage 4B-2 is ready for review.

## Stage 4B-1 complete — local startup and genre/date filters

The local launcher reads the repository's Git-ignored `.env` through python-dotenv.
Explicit environment values win, and supplying factory test configuration skips the
file. The example has blank credential fields. The launcher checks port 5000 before
starting Flask on loopback. See the [startup instructions](../README.md).

`/movies/filter` loads the Genre lookup, requires one of its stable IDs, and uses
bound parameters for the Stage 2 genre/date join. Either date is optional. Results
use known release dates, include the start, exclude the end, and sort by descending
release date then TMDB ID. At most 20 rows link to MongoDB profiles. The back link
restores the filter. Broad joins can time out. The live Action example exceeded a
two-second cap and completed in about 3.3 seconds with a five-second query cap and
a six-second cursor read timeout.

All 67 focused tests passed (42 previous, 17 filter, 8 configuration/startup).
An independent local restart passed both health checks. The live dropdown had
19 genres. Action on 15 July 2010 returned two movies in ID order, including
Inception (27205). Opening the profile and returning restored both results.
The empty-range check, title search, and narrow-screen layout also passed.
Verification used read-only queries. Work stopped at Stage 4B-1.

Files added: `run_app.py`, `app/filters.py`, three discovery templates
(`movie_filters.html`, `_discovery_nav.html`, `_movie_results.html`), and
`tests/test_app_config.py` / `tests/test_app_filters.py`. Files updated:
`app/__init__.py`, `app/config.py`, `app/db.py`, `app/routes.py`, four templates
(`base.html`, `movies.html`, `movie_profile.html`, `profile_error.html`),
`app/static/app.css`, `requirements.txt`, `.env.example`, the README and this status.

## Stage 4A-3 closeout (historical)

MySQL search results now link by original TMDB ID to `/movies/<movie_id>` profiles
retrieved from MongoDB with a bounded BSON Int64 `_id` lookup. The responsive
profile includes exact ratings/finances, UTC dates, embedded relationships and
expandable preserved source metadata. Missing values and ambiguous companies are
handled without inventing data; invalid/missing/unavailable profiles return safe
400/404/503 pages. Search semantics and database connections remain unchanged.

All 42 focused application tests passed, including the existing 26. Live search →
Inception profile → search navigation, a sparse profile, Dear Ex's AMBIGUOUS company
provenance, validation and both health checks passed. Desktop/mobile layouts were
reviewed. See [implementation, file list and verification](stage4a3_profiles.md).
Stage 4A is ready for completion and integration review. Stage 4B has not started.
No database/dependency changes, historical imports/tests, commit or push occurred;
pre-existing uncommitted work was retained.

## Stage 4A-2 closeout (historical)

Read-only MySQL title-prefix search is available at `/movies`, with a homepage
entrypoint, responsive Jinja2 results, parameterized queries and a fixed 20-row
limit. Stage 2 escaping, collation, projection and title/ID ordering are preserved.
Blank input never queries; input length and execution time are bounded. No new
dependencies, database objects or write operations were introduced.

All 26 focused application tests passed. After the user restarted Flask in their
credential-bearing PowerShell session, live searches and both `/health` checks
passed. `Star` returned 20 rows, `Inception` seven; symbol escaping, collation
equivalence, validation and desktop/mobile display were verified. See
[implementation and verification](stage4a2_search.md). Stage 4A-3 is not implemented;
MongoDB profiles, analytics, CRUD and cross-database comparisons remain deferred.
No commit or push was made, and the pre-existing uncommitted work was preserved.

## Stage 4A-1 closeout (historical)

The Flask/Jinja2/Bootstrap application foundation is implemented under `app/`.
Homepage and read-only `/health` route are available; search, dashboards and CRUD
remain unimplemented. The existing `.venv` is reused with Flask 3.1.3,
mysql-connector-python 9.7.0 and unchanged PyMongo 4.19.0. Twelve focused application
tests passed; localhost HTTP startup and MongoDB ping were verified. MongoDB was
restarted with its existing storage after finding it stopped. MySQL84 is running,
but Python connectivity awaits locally supplied application credentials.
See [startup instructions, verification and limitations](stage4a1_application.md).

Stages 1–3 are already committed at `91346b6`; older closeout text below describes
the state before that commit. The pre-existing untracked `stage4_handoff.md` was
preserved. No Stage 4 commit/push, database record/schema changes, ETL/import rerun
or Stage 4A-2 implementation was performed.

## Objective and approved architecture

INF2003 Movie Industry Intelligence Platform supports movie search/filtering and
industry analytics from the TMDB dataset. Deterministic Python ETL produces
normalized relational CSVs for MySQL and a separate movie-linked source export
for MongoDB. MySQL stores movie attributes and
genre/company/country/spoken-language associations in nine base tables. MongoDB
stores the same cleaned movie snapshot with embedded associations and preserved
semi-structured/text source content. Its approved model and full import are complete.
No Data Warehouse, materialized tables or caching system
has been introduced. The application foundation now uses Flask, Jinja2 and
Bootstrap 5, with MySQL title-prefix search and MongoDB movie profiles.
Chart.js and analytics are deferred.

## Completed milestones

- **Part 1:** full dataset inspection, deterministic cleanup/deduplication,
  persistent lookup-ID registry, audit outputs and nine-table relational schema.
  The original dataset was preserved. ETL also produced `movie_nosql_source.csv`.
- **Stage 1:** MySQL Community Server **8.4.13**, database `movie_industry_db`,
  deployed locally at `127.0.0.1:3306`. Full import committed **5,544,613 rows**
  across **nine tables**, including **1,499,494 movies**. Import diagnostics,
  count, duplicate-key and orphan checks passed. LOCAL INFILE was restored to OFF
  and a database backup was created outside the repository.
- **Stage 2A:** four verified SQL examples: literal title-prefix search,
  genre/date filtering, top-rated ranking and highest-revenue ranking. Queries
  expose configurable parameters and deterministic result ordering.
- **Stage 2B:** five verified reusable views: `v_genre_year_analytics`,
  `v_company_analytics`, `v_financial_year_analytics`, `v_country_analytics` and
  `v_spoken_language_analytics`. Five analytical examples apply presentation
  filters/sorting/limits. Views use `SQL SECURITY INVOKER` without fixed DEFINER
  accounts. Rating averages require at least 100 votes; unknown release years
  remain NULL groups. Financial counts distinguish missing values, and difference/
  ROI calculations require both reported values to be positive.
- **Stage 2C:** nine estimated plans reviewed and selected queries measured.
  Company comparisons now rank association counts before fetching movie details:
  16,252 Movie lookups for five labels, completing in 2,657 ms; the original
  query did not complete within the 10-second limit. All compared outputs matched.
  The authorized `idx_movie_rating_votes_id (vote_average DESC, vote_count DESC,
  movie_id ASC)` was retained: controlled top-rated means fell from **6,324.50 ms
  to 4.78 ms**, replacing a full scan/filesort with automatic index range access.
  All 20 result rows and their ordering matched. Allocation is approximately
  **35.58 MiB**, with additional write maintenance. Small-sample/cache-sensitive
  timings are observations, not general guarantees. See [performance report](stage2c_performance.md).

- **Stage 3A:** movie-centric MongoDB document model reviewed and approved;
  one `movies` collection with original TMDB identity, embedded label metadata,
  exact numeric types, preserved source text and company parsing provenance.
- **Stage 3B:** local MongoDB Community **8.0.34**, mongosh **2.14.1** and
  PyMongo **4.19.0** configured and verified. Reused Python **3.12.10** with an
  ignored project `.venv`. Server runs as a user process at **127.0.0.1:27017**,
  without authentication, bound only to loopback. Shell/Python pings and a
  synthetic BSON insert/read/delete test passed; scratch database removed.
  At Stage 3B closeout only system databases remained, with no TMDB import or loader.
  See [setup and restart commands](mongodb_setup.md).
- **Stage 3C-A:** implemented a disk-backed, key-joined BSON preparation and batched
  insertion loader with separate full-load flags and fresh-namespace safeguards.
  Seven offline tests and a live test of five representative movies passed, covering
  exact BSON types, nulls, preserved metadata, SAFE/HEURISTIC/AMBIGUOUS companies,
  duplicate rejection and existing-collection protection. Scratch collection removed;
  no full preparation/import, production collection/index or analytics created.
  See [loader commands and retry policy](mongodb_loader.md).
- **Stage 3C-B:** full MongoDB import validated and published on **3 November 2026**
  as **`movie_industry_db.movies`**, with **1,499,494 documents**. All documents
  matched the fingerprinted prepared BSON stream byte-for-byte; Int64 IDs are unique.
  Embedded totals match ETL: **1,258,628 genres**, **887,215 companies**,
  **828,652 countries**, **873,795 spoken languages**. Financial NULL counts and
  SAFE/HEURISTIC/AMBIGUOUS audit counts match their baselines; all **596 AMBIGUOUS**
  records retain provenance with no company links. No insertion errors or unresolved
  batches. Publication renamed validated `movies_stage_full02` without overwriting
  any target; strict validation and the sole automatic `_id` index were preserved.
  A one-line SQLite join-order correction resolved a preparation performance issue;
  seven offline tests and the live sample test passed again before the fresh full02
  preparation. The stopped full01 preparation is retained and was never imported.
  The local server was restarted before final validation, using existing storage;
  no reimport was needed. See [import evidence](stage3cb_mongodb_import_results.json).
- **Stage 3D-A:** four reusable read-only mongosh search/filter scripts implemented
  under `mongodb/queries/`. Each returned 20 rows once within a 10-second server
  limit: title prefix 1,037 ms, genre/date 961 ms, top rated 1,159 ms, highest
  revenue 775 ms (single-run client fetch observations, not benchmarks).
  Genre/date and both rankings matched every SQL value and row order. Title results
  intentionally use binary ordering and differ from MySQL `utf8mb4_unicode_ci`;
  regex case-insensitivity does not promise matching collation semantics. BSON
  types, projections, filters, ordering and limits passed checks; no timeout/retry,
  document change, aggregation pipeline or secondary index was introduced.
  See [query usage and semantics](../mongodb/queries/README.md) and
  [verification evidence](stage3da_mongodb_query_results.json).
- **Stage 3D-B:** five read-only mongosh aggregation scripts implemented under
  `mongodb/aggregations/`, matching the SQL analytics formulas, default parameters
  and deterministic ordering. Each ran once: genre 11 rows / 2,737 ms, company
  5 / 6,047 ms, financial/year 3 / 2,882 ms, country 5 / 2,064 ms and spoken
  language 5 / 2,140 ms. All completed within 30 seconds with disk spill permitted;
  times are single-run fetch observations, not benchmarks. All returned values
  and ordering matched SQL within documented decimal-average rounding tolerances;
  counts and financial totals matched exactly. Genre/company/financial comparisons
  used live SQL. Country/language SQL hit their 30-second cap without retry, so
  comparisons used verified Stage 2B output for the same snapshot. Seven in-memory
  fixture documents verified NULL/zero/year handling, rating eligibility, multi-label
  isolation, BSON types and exact financial calculations. No data, SQL views,
  collections or indexes were changed. See [usage and semantics](../mongodb/aggregations/README.md)
  and [verification evidence](stage3db_mongodb_aggregation_results.json).
- **Stage 3D-C:** completed evidence-based MongoDB indexing. Retained
  `idx_movies_rating_votes_id`, `idx_movies_revenue_id` and
  `idx_movies_genre_date_id` (**71.05 MiB** combined). Automatic index scans
  removed search blocking sorts and reduced document fetches from 1,499,494 to
  20. Controlled two-run mean fetch times: rating **1,089.20 → 0.74 ms**,
  revenue **696.30 → 0.58 ms**, genre/date **902.25 → 0.77 ms**. A title/ID
  index still scanned 986,914 keys and improved only 17.35%; it was removed.
  An equivalent early genre/date filter lets genre trends reuse the retained index:
  **2,501.80 → 130.80 ms**, examining 13,041 movies. Outputs and BSON types match;
  boundary/optional-filter fixtures passed. Other analytics retain full scans;
  company grouping spilled three times in its bounded review. The server was
  restarted using existing storage; final metadata still shows 1,499,494 movies
  and the original `_id_` index. No movie, MySQL or ETL changes. Measurements are
  small local samples, not cross-engine benchmarks. See [performance report](stage3dc_mongodb_performance.md).
- **Stage 3 closeout:** added [idempotent retained-index setup](../mongodb/indexes/README.md),
  matching live names, key order/directions and options. Offline creation/conflict
  guards and two live no-op runs passed; all four indexes, collection options,
  1,499,494-document count and document size remained unchanged. Git review found
  only intended source/docs/tests pending; database dumps, preparation artifacts,
  large datasets, credentials and temporary logs are excluded. The tracked lookup-ID
  registry remains intentional. No commit/push or application development was performed.

## Data-quality decisions and limits

- Invalid movie IDs/missing titles are rejected; duplicate selection is
  deterministic. Lookup identities are case-sensitive cleaned source labels with
  persistent surrogate IDs, not verified real-world identities or TMDB company IDs.
- SAFE/HEURISTIC company parses are retained; AMBIGUOUS fields contribute no
  normalized company links. Exact raw fields and audit provenance are preserved.
- Zero runtime/budget/revenue becomes analytical NULL during ETL. Reported
  finances have no assumed currency or verification; source outliers remain.
  Revenue minus budget is not an assertion of accounting profit.
- Valid old/future dates remain; missing dates are not assigned invented years.
  Rating averages describe eligible movies, not the entire catalog.
- Junction primary keys prevent duplicate associations. Multinational and other
  multi-label productions appear in several groups; group counts are not additive
  distinct-movie totals. Production countries do not establish company headquarters.
- Spoken-language labels remain separate from `Movie.original_language` codes.
  No code/name mapping is inferred. MongoDB keywords remain unsplit source text;
  no SQL keyword tables or invented boundaries were added.

## Stage 3 closeout state (historical; see latest update above)

**Stage 3 closeout is complete and ready for the user's Git commit.
MongoDB has the original `_id_` index plus three retained secondary
indexes. Further application/CRUD work requires a separately authorised stage.**
Do not rerun full loading or replace the published `movies`
collection. Successful preparation files are retained under ignored
`data/mongodb/full02/`; historical staging names must not be treated as production.
The local MongoDB server was left running;
it is not a Windows service and must be restarted after reboot/logoff using the
documented commands. Stage 3B narrowed the design roadmap to environment setup only.
The populated MySQL database retains nine base tables, five views, nine PKs, eight FKs,
four unique-name constraints, 17 CHECKs and **25 physical indexes** (nine PK,
four unique, 12 secondary). `sql/schema.sql` matches the retained ranking index;
no other indexes were removed. Broad analytics aggregation and random Movie
lookups remain potential future tuning work, subject to workload evidence.

Do not rerun schema creation, empty-table fixtures, ETL or imports against this
completed deployment. MySQL84 must be running; the saved `movie_stage1b` login
path is external to Git. Direct authentication was restored and verified during
Stage 2C without copying/resetting passwords. The Stage 2C closeout changed repository
files only and read live MySQL index metadata; it did not recreate that index.

Git intentionally excludes full raw/processed datasets, transport files, raw
audit CSVs/logs, credentials and backups. The existing small inspection sample
and column profile remain tracked, along with the approximately 6.45 MiB lookup
ID registry required to preserve stable IDs. Historical deployment/import JSON
reports retain their original milestone counts. Stage 2 SQL/report files are already
tracked and unchanged. Pending Stage 3 files include implementation, documentation,
verification summaries, targeted tests and ignore rules; nothing has been staged,
committed or pushed by this closeout.

## File map for future work

| Path | Purpose |
| --- | --- |
| `README_ETL.md`, `dataset_inspection_report.md` | ETL contract and source findings |
| `src/etl/`, `data/audit/etl_summary.md` | Existing ETL code and completed-run summary |
| `data/audit/lookup_id_registry.json` | Persistent lookup identities; preserve |
| `data/processed/movie_nosql_source.csv` | Local, ignored input for planned MongoDB work |
| `docs/mongodb_document_model.md` | Approved Stage 3A document model and data-preservation contract |
| `docs/mongodb_setup.md` | Completed Stage 3B versions, connection/configuration, restart commands and verification |
| `src/database/load_mongodb.py`, `docs/mongodb_loader.md` | Stage 3C-A loader, preparation/loading commands and safe retry policy |
| `tests/test_mongodb_loader.py`, `tests/test_mongodb_live_sample.py` | Offline fixture tests and explicitly enabled five-movie live smoke test |
| `docs/stage3cb_mongodb_import_results.json` | Completed MongoDB full-import validation and protected publication evidence |
| `mongodb/queries/`, `docs/stage3da_mongodb_query_results.json` | Four MongoDB search/filter queries, usage/semantics and once-per-query SQL comparison evidence |
| `mongodb/aggregations/`, `docs/stage3db_mongodb_aggregation_results.json` | Five MongoDB analytics pipelines, semantics and bounded live/SQL comparison evidence |
| `docs/stage3dc_mongodb_performance.md`, `data/audit/stage3dc_*.log` | Index decisions, controlled timing/plan evidence and genre prefilter optimisation |
| `mongodb/indexes/create_indexes.js`, `mongodb/indexes/README.md`, `tests/test_mongodb_indexes.js` | Idempotent recreation of retained indexes after validated publication; conflict guards and usage |
| `sql/schema.sql`, `sql/schema_validation.sql` | Current base DDL and read-only metadata checks |
| `sql/queries/`, `sql/views/analytics_views.sql` | Four search/five analytical examples and five views |
| `docs/relational_schema.md`, `docs/database_import.md` | Schema decisions and completed import workflow |
| `docs/stage1b_live_results.json`, `docs/stage1cb_import_results.json` | Historical live deployment/import evidence |
| `docs/stage2c_performance.md`, `data/audit/stage2c_*.log` | Portable performance summary and ignored local raw evidence |
| `src/database/`, `tests/test_schema.py`, `tests/test_live_schema.py` | Existing deployment tools and offline schema/runner checks |
