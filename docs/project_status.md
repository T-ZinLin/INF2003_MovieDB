# Project status — 3 November 2026

## Objective and approved architecture

INF2003 Movie Industry Intelligence Platform supports movie search/filtering and
industry analytics from the TMDB dataset. Deterministic Python ETL produces
normalized relational CSVs for MySQL and a separate movie-linked source export
for MongoDB. MySQL stores movie attributes and
genre/company/country/spoken-language associations in nine base tables. MongoDB
stores the same cleaned movie snapshot with embedded associations and preserved
semi-structured/text source content. Its approved model and full import are complete.
No Data Warehouse, materialized tables or caching system
has been introduced. Application/dashboard work is not implemented here.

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

## Current state and next stage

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
