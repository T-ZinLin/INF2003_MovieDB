# Project status — 31 October 2026

## Objective and approved architecture

INF2003 Movie Industry Intelligence Platform supports movie search/filtering and
industry analytics from the TMDB dataset. Deterministic Python ETL produces
normalized relational CSVs for MySQL and a separate movie-linked source export
for the planned MongoDB implementation. MySQL stores movie attributes and
genre/company/country/spoken-language associations in nine base tables. MongoDB
will address the preserved semi-structured/text source content; its design and
implementation remain pending. No Data Warehouse, materialized tables or caching
system has been introduced. Application/dashboard work is not implemented here.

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
  No code/name mapping is inferred. Keywords remain unsplit source text for later
  MongoDB work; no SQL keyword tables or invented boundaries were added.

## Current state and next stage

**Stage 2 is complete. Next planned stage: MongoDB implementation, not started.**
The populated database retains nine base tables, five views, nine PKs, eight FKs,
four unique-name constraints, 17 CHECKs and **25 physical indexes** (nine PK,
four unique, 12 secondary). `sql/schema.sql` matches the retained ranking index;
no other indexes were removed. Broad analytics aggregation and random Movie
lookups remain potential future tuning work, subject to workload evidence.

Do not rerun schema creation, empty-table fixtures, ETL or imports against this
completed deployment. MySQL84 must be running; the saved `movie_stage1b` login
path is external to Git. Direct authentication was restored and verified during
Stage 2C without copying/resetting passwords. This closeout changed repository
files only and read live index metadata; it did not recreate the index.

Git intentionally excludes full raw/processed datasets, transport files, raw
audit CSVs/logs, credentials and backups. The existing small inspection sample
and column profile remain tracked, along with the approximately 6.45 MiB lookup
ID registry required to preserve stable IDs. Historical deployment/import JSON
reports retain their original milestone counts. Stage 2 SQL/report files must be
included in the user's pending commit; no commit or push was performed here.

## File map for future work

| Path | Purpose |
| --- | --- |
| `README_ETL.md`, `dataset_inspection_report.md` | ETL contract and source findings |
| `src/etl/`, `data/audit/etl_summary.md` | Existing ETL code and completed-run summary |
| `data/audit/lookup_id_registry.json` | Persistent lookup identities; preserve |
| `data/processed/movie_nosql_source.csv` | Local, ignored input for planned MongoDB work |
| `sql/schema.sql`, `sql/schema_validation.sql` | Current base DDL and read-only metadata checks |
| `sql/queries/`, `sql/views/analytics_views.sql` | Four search/five analytical examples and five views |
| `docs/relational_schema.md`, `docs/database_import.md` | Schema decisions and completed import workflow |
| `docs/stage1b_live_results.json`, `docs/stage1cb_import_results.json` | Historical live deployment/import evidence |
| `docs/stage2c_performance.md`, `data/audit/stage2c_*.log` | Portable performance summary and ignored local raw evidence |
| `src/database/`, `tests/test_schema.py`, `tests/test_live_schema.py` | Existing deployment tools and offline schema/runner checks |
