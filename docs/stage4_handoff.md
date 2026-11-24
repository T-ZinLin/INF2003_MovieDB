# Stage 4 technical handoff

**Repository:** `C:\UNI WORK\INF2003_MovieDB` · **Reviewed:** 3 November 2026.
This handoff records the 3 November state, when stages 1–3 were complete and
Stage 4 implementation had yet to begin. For the completed application, see
the [user manual](user_manual.md) and [project status](project_status.md).

## 1. Repository map

| Location | Existing contents / purpose |
| --- | --- |
| `src/etl/`, `README_ETL.md` | Completed cleaning, identity selection, conservative parsers and validation |
| `src/database/` | Python preparation, import, backup and verification CLIs; not an application backend |
| `sql/schema.sql`, `sql/schema_validation.sql` | Current MySQL schema, constraints/indexes and metadata checks |
| `sql/queries/`, `sql/views/analytics_views.sql` | Four search/ranking examples, five analytics examples and five reusable views |
| `mongodb/queries/`, `mongodb/aggregations/` | Four mongosh search scripts and five pipelines; each directory has usage/semantics documentation |
| `mongodb/indexes/create_indexes.js`, `mongodb/indexes/README.md` | Idempotent recreation of the three retained indexes after validated publication |
| `tests/` | ETL, SQL/import, MongoDB loader and index-guard tests; live tests have separate prerequisites |
| `docs/` | Schemas/model, deployment/loading instructions, validation summaries and performance evidence |
| `data/processed/`, `data/import/`, `data/mongodb/` | Local ignored CSVs, SQL transport and MongoDB preparation artifacts; not runtime application storage |
| `data/audit/lookup_id_registry.json` | Tracked stable lookup-ID registry; preserve it |

No application/frontend directory, `package.json`, `pyproject.toml`, requirements
file or dependency lockfile currently exists. `.venv`, datasets, database dumps,
SQLite/BSON preparation and temporary logs are ignored. A new clone will not
contain the populated databases or full inputs; deployment/data access is separate.

## 2. Completed database implementation

- **MySQL 8.4.13:** `movie_industry_db`, **1,499,494 Movie rows**; nine base tables
  (`Movie`, four lookups and four `Movie_*` junctions), five views and 25 physical
  indexes, with InnoDB FK/unique/CHECK enforcement. See [relational schema](relational_schema.md).
- **MongoDB 8.0.34:** `movie_industry_db.movies`, **1,499,494 validated documents**,
  with strict BSON validation. Original TMDB `_id` is Int64; ratings/finances are
  nested and genres/accepted companies/countries/spoken languages are embedded.
  `_id_` plus three secondary indexes are deployed. See [document model](mongodb_document_model.md).
- MongoDB [loading](mongodb_loader.md) uses fingerprinted preparation, fresh staging
  and validation before publication; it is not an incremental-update or sync service.

## 3. Python reuse boundaries

| Module | Concrete reusable functions / role |
| --- | --- |
| `src/database/load_mongodb.py` | `integer()`, `movie_id()`, `decimal128()` enforce exact BSON conversion; `build_document(movie, source, arrays, audit)` assembles already-joined processed data; `schema()` returns the validator; `document_batches()` streams BSON; `prepare()`/`load()` are guarded import operations |
| `src/database/prepare_import.py` | `decimal_fits()`, `validate_value()`, `encode_field()`, `sha256()`, `prepare()` support SQL transport/type validation |
| `src/database/run_sql.py` | `sql_text()`, `verify_transport()`, `client_command()` support explicit deployment/import/validation actions through the MySQL CLI |
| `src/database/verify_live_schema.py` | `Client.run()`/`rows()` wrap MySQL subprocesses; `verify_metadata()` checks schema. These are administrative/test utilities, not pooled request handlers |
| Other `src/database/` scripts | `import_full_dataset.py`, `smoke_bulk_import.py`, `backup_mysql.py` provide operational CLIs |
| `src/etl/parsers.py`, `validators.py` | `clean_text()`, `parse_labels()`, `parse_companies()`/`CompanyParse`, `parse_movie_id()`, `clean_scalar()`, `clean_movie()` encode approved ETL rules; `clean_tmdb.run_pipeline()` orchestrates ETL |

Reuse contracts and conversion logic deliberately: `build_document()` expects CSV
strings, resolved associations and matching provenance, **not an HTTP edit payload**.
Do not rerun ETL/import from a request handler. No Python search/analytics repository
layer exists yet. Translate existing SQL predicates and mongosh filter/projection/
sort/pipeline objects into driver calls; do not launch shell scripts per web request.

## 4. Dependencies and connection setup

| Component | Verified local setup / configuration |
| --- | --- |
| Python | `.venv\Scripts\python.exe`, **3.12.10**; installed packages: `pymongo 4.19.0`, `dnspython 2.9.1`, `pip 25.0.1`. ETL and SQLite use the standard library; `bson` comes from PyMongo |
| MySQL | TCP **127.0.0.1:3306**, database `movie_industry_db`, Windows service **MySQL84**. CLI: `C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe`; existing login path `movie_stage1b` is outside Git |
| MongoDB | `mongodb://127.0.0.1:27017/?directConnection=true`, database `movie_industry_db`, collection `movies`; loader accepts `MONGODB_URI`. Standalone, loopback-only, no authentication/TLS; 2 GiB WiredTiger cache |
| Mongo tools/runtime | mongosh **2.14.1** and server binaries under `%LOCALAPPDATA%\Programs\INF2003-MongoDB\`; config/data/log under `%LOCALAPPDATA%\INF2003-MovieDB\mongodb\` |
| JavaScript tooling | Node **24.14.1** is available locally for the offline index test; this is not an existing Node backend/frontend project |

MongoDB runs as a user process, **not a Windows service**; follow
[restart instructions](mongodb_setup.md) after reboot/logoff. MySQL service startup
may require Administrator PowerShell. Live connectivity was not rechecked here.

There is **no MySQL Python driver or web framework in the project environment**.
The CLI login path does not establish an application's connector configuration:
Stage 4 must choose a driver, connection/pooling lifecycle and externally supplied
credentials/privileges. Browser access belongs behind the backend; these local
settings are not public deployment configuration. Add an application dependency
manifest when implementation is authorised.

## 5. Existing application-facing behaviour

Both engines implement `movie_title_prefix`, `movies_by_genre_date`,
`top_rated_movies` and `highest_revenue_movies`, with configurable parameters,
projections, deterministic sorting and limits; HTTP endpoints/pagination do not exist.

Five analytics correspond to SQL views: genre/year, company, financial/year,
production country and spoken language. Defaults/formulas are documented in
[MongoDB query usage](../mongodb/queries/README.md) and
[aggregation usage](../mongodb/aggregations/README.md). Rating averages require
100 votes; financial comparisons/ROI require positive budget/revenue pairs.

MongoDB retains `idx_movies_rating_votes_id`, `idx_movies_revenue_id` and
`idx_movies_genre_date_id`; genre trends uses an early filter before unwind.
The title index was removed. Case-insensitive MongoDB regex plus binary sorting
does **not** reproduce MySQL `utf8mb4_unicode_ci` matching/order. Preserve literal
prefix escaping; never promise accent-equivalent results. Broad company/country/
language/financial analytics still scan substantial data, and company grouping can
spill. Preserve execution caps and bounded output; do not run all analytics on
every UI interaction. See [MongoDB](stage3dc_mongodb_performance.md) and
[MySQL](stage2c_performance.md) evidence rather than assuming cross-engine speedups.

## 6. Integration work still required

**Available:** populated databases, typed schemas, verified query logic, lookup IDs,
embedded movie profiles, conversion contracts and operational/testing examples.
**Not implemented:** backend routes/services, driver-based search adapters, response
schemas/serialization, input validation for requests, connection pooling, pagination,
frontend pages/charts, application authentication/authorisation, CRUD, cross-database
synchronisation, application integration tests or application deployment.

Define JSON mappings for SQL `movie_id`/MongoDB `_id`, NULL versus omitted fields,
UTC dates and exact Int64/Decimal128 values (strings or a typed representation,
not lossy JavaScript numbers). Adapt SQL examples' SELECT logic to parameterized
driver queries; their session PREPARE/EXECUTE wrappers are CLI examples. Mongosh
IIFEs are not exported application functions. Movie-detail and lookup-option
endpoints still need implementation.

## 7. Identity, synchronisation and CRUD constraints

Both databases currently represent a **frozen processed snapshot**. There is no
dual-write service, outbox, change-stream consumer, reconciliation job or shared
transaction across MySQL/MongoDB. The approved model recommends MySQL ownership of
shared structured fields and MongoDB ownership of genuinely Mongo-only content;
that is a **future design recommendation, not implemented synchronisation**.

Before enabling writes, decide ownership, allowed edits and new-ID policy; specify
idempotent propagation, retries, deletes, failure visibility and reconciliation.
Do not report a successful dual write merely because one database committed. MySQL
FKs use RESTRICT, so delete links explicitly within the appropriate transaction.
Embedded label corrections require updating every affected MongoDB copy. Current
MongoDB is standalone; do not assume replica-set transaction/change-stream support.

Preserve TMDB identities (no ObjectId substitution or AUTO_INCREMENT); lookup IDs
are case-sensitive project labels, not verified external company/country IDs.
Keep financial NULL/precision rules, literal `NA`/`None`/`null` text, unsplit keywords,
raw source/provenance and exclusion of AMBIGUOUS company links. Do not infer language
code/name mappings or company headquarters; revenue minus budget is not accounting
profit. The detailed preservation contract remains in the document model.

## 8. Choosing the Stage 4 stack — decisions, not implementation

- **Python** reuses PyMongo and conversion rules; JavaScript/TypeScript would need
  application drivers and equivalent validation. No backend framework is selected.
- **Server-rendered UI:** suitable if simple forms/tables/charts and one deployment
  meet requirements. **Separate frontend:** consider if richer interaction justifies
  API/build tooling and potentially CORS/two development processes. Neither exists.
- Confirm assessment requirements/team familiarity, read-only versus CRUD scope,
  and engine-comparison versus unified views before choosing frameworks. A read-only
  search/detail/analytics slice can proceed without synchronisation; CRUD requires
  the ownership/recovery design above. Keep bounded queries, validation and precise
  serialization in the backend.

Do not rerun completed imports, empty-deployment fixtures or schema creation against
the populated databases. No Stage 4 code, database changes, commit or push was made
for this handoff.
