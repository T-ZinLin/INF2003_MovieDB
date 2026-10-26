# MySQL/MariaDB bulk import preparation

**Current status — Stage 1C-B complete, 26 October 2026:** the full import committed **5,544,613 rows** with zero diagnostics. All nine counts match; primary-key duplicate and orphan-FK checks returned zero. LOCAL INFILE was restored to OFF. See [actual import results](stage1cb_import_results.json). The earlier empty-table/no-import statements below describe historical stages; the production database is now populated. Do not rerun creation, fixture tests requiring empty tables, or the importer against it.

**Stage 1B completed on 26 October 2026:** the existing schema was created and verified on local MySQL Community Server 8.4.13. All 43 controlled live checks passed and all nine tables are empty after cleanup. **No bulk import has occurred.** Server LOCAL INFILE remains OFF. See [Stage 1B evidence and remaining import checks](stage1b_live_deployment.md). The processed CSVs and transport files remain unchanged.

**Stage 1C smoke tests passed:** one isolated load committed with exact values and no diagnostics; an intentionally invalid decimal produced a warning, the existing guard raised error 1062, and both provisional rows rolled back on disconnect. The scratch table was removed, all nine production tables remain empty, and server LOCAL INFILE was restored to OFF. No importer fix was needed. See [smoke-test results](stage1c_smoke_results.json). Enable LOCAL INFILE explicitly for the later approved full import; that import has not started.

## Files

| File | Purpose |
| --- | --- |
| `sql/schema.sql` | Finalized nine-table schema; popularity is DECIMAL(20,16) |
| `sql/create_database.sql` | Creates/selects movie_industry_db and includes schema.sql |
| `sql/import_data.sql` | Nine LOAD DATA LOCAL INFILE operations and failure guards |
| `sql/post_import_validation.sql` | Counts, PKs, duplicate pairs, orphan FKs, NULLs, extrema and joined samples |
| `sql/schema_validation.sql` | Existing read-only schema inspection |
| `src/database/prepare_import.py` | Standard-library streaming CSV-to-transport preparation; no DB connection |
| `src/database/run_sql.py` | Explicit command-line database runner; never called by preparation |
| `docs/datatype_review.json` | Current measurements and processed-file SHA-256 hashes |
| `tests/test_import.py`, `tests/test_schema.py` | Transport, precision and static SQL contract regressions |

## Precision review

The entire cleaned Movie CSV has been scanned. Popularity needs **4 integer digits and 16 fractional digits**, so **DECIMAL(20,16)** preserves all values exactly, including the 292 that the former DECIMAL(18,6) would round. Its observed range is 0–2994.357. No other schema datatype changed. All vote_average, budget, revenue, runtime and vote_count values fit their existing types. See the [full numeric table and rationale](relational_schema.md#decimal-precision-decision).

## Expected order and counts

These are actual CSV record counts, not physical-line counts; quoted text can contain newlines. They match all nine user-supplied latest-ETL counts.

| Order | Table | Processed CSV | Expected rows |
| ---: | --- | --- | ---: |
| 1 | Movie | movies.csv | 1,499,494 |
| 2 | Genre | genres.csv | 19 |
| 3 | Production_Company | production_companies.csv | 196,374 |
| 4 | Country | countries.csv | 250 |
| 5 | Language | languages.csv | 186 |
| 6 | Movie_Genre | movie_genres.csv | 1,258,628 |
| 7 | Movie_Company | movie_companies.csv | 887,215 |
| 8 | Movie_Country | movie_countries.csv | 828,652 |
| 9 | Movie_Language | movie_languages.csv | 873,795 |

The Movie table has 1,411,281 NULL budgets, 1,474,046 NULL revenues and 474,737 NULL runtimes. Expected vote_average min/max: 0/10; revenue: 1/4,999,999,999; popularity: 0/2994.357. The post-import script includes these values alongside actual results. PK duplicates, duplicate junction pairs and orphan references must all be zero.

## Why a separate transport format

Python's CSV reader handles the ETL's headers, doubled quotes, quoted commas and embedded newlines. `prepare_import.py` reads each record once, validates numeric/date/boolean conversions and emits a separate UTF-8 escaped TSV. Numeric decimal strings are copied without quantization; dates retain YYYY-MM-DD; only the boolean transport spelling changes from True/False to 1/0. No CSV is rewritten.

The SQL loader uses tab delimiters, LF records, no enclosure character and backslash escaping. Empty CSV cells become `\N`; literal backslashes are escaped first, so text `\N`, `NULL`, `None` and `NA` remain text. Tabs, LF, CR, NUL, backspace and Ctrl-Z are escaped; quotes and commas need no special handling in TSV. Each file has one header, skipped with `IGNORE 1 LINES`. This matches the documented [MySQL LOAD DATA format](https://dev.mysql.com/doc/refman/8.0/en/load-data.html).

Output defaults to ignored `data/import/*.tsv` plus `manifest.json`, published only when all nine files succeed. Preparation never overwrites an existing output directory. Failed `.import-stage-*` directories are retained for inspection. The manifest records source/transport hashes and row counts. Keep the ETL stopped during preparation and import. The runner verifies hashes and reviewed counts before connecting for an import.

The prepared transport files already exist for this snapshot. To prepare a fresh set later, choose a new output directory or deliberately relocate the old generated directory first. For a fresh checkout with no `data/import`:

```powershell
python src/database/prepare_import.py
```

Both `--input-dir` and `--output-dir` accept Windows paths. The default paths resolve from the project location, not the shell's current directory. SQL uses only relative `data/import/...` paths; the runner sets the client working directory to the project root. Moving the whole project needs no path edits. If using a custom output directory, update that common path prefix in `import_data.sql` and the runner's transport verification path together. LOAD DATA requires literal filenames; a SQL `@directory` variable cannot simply replace its INFILE argument.

## Server/client prerequisites

Use an installed, supported MySQL/MariaDB release with enforced CHECK constraints (feature minimum MySQL 8.0.16 / MariaDB 10.2.1), InnoDB and utf8mb4. Standard 16 KiB InnoDB pages support the full schema indexes. On MariaDB, verify `check_constraint_checks=ON` before starting the import. The existing schema inspection script reports relevant settings. See [schema compatibility details](relational_schema.md#mysqlmariadb-compatibility).

Enable `local_infile=ON` on the server. An administrator can set it for the running instance with `SET GLOBAL local_infile = ON;`, or configure `[mysqld] local_infile=ON` in the server option file. The client must also enable LOCAL; the runner supplies `--local-infile=1` only for import. Enable this for the trusted server used for this project. See [MySQL LOCAL configuration/security](https://dev.mysql.com/doc/refman/8.0/en/load-data-local-security.html) and [MariaDB LOCAL settings](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/load-data-into-tables-or-index/load-data-infile).

Creation needs CREATE and REFERENCES privileges for the target database/tables. Import needs INSERT, SELECT and CREATE TEMPORARY TABLES; validation needs SELECT (and normal metadata visibility for schema inspection). LOCAL reads client-side files and needs no server FILE privilege or relaxation of secure_file_priv. Allocate disk space for tables, indexes, server temporary files and the transaction's undo/redo; transport preparation also creates a separate roughly 550 MiB file set.

`import_data.sql` sets utf8mb4, explicit strict/date modes, `foreign_key_checks=1`, `unique_checks=1`, diagnostic storage and SQL notes. It intentionally uses a mode without NO_BACKSLASH_ESCAPES so the SQL separator literals have their defined meaning. The client runner disables reconnect and continue-on-error, uses batch mode and prompts for a password rather than storing it. It bypasses normal option files with `--no-defaults`; configure its explicit host/port/user/client flags instead of relying on my.ini client defaults.

## Running later on Windows

These commands **connect to and change a database** only when you explicitly run them. Python 3.10+ and an installed mysql/mariadb CLI are required. The sequence below describes a fresh deployment; **the create step has already completed locally in Stage 1B and must not be rerun against that existing database**. Run later approved actions one at a time and continue only after success:

```powershell
python src/database/run_sql.py create --client mysql --user YOUR_USER
python src/database/run_sql.py schema-check --client mysql --user YOUR_USER
python src/database/run_sql.py import --client mysql --user YOUR_USER
python src/database/run_sql.py validate --client mysql --user YOUR_USER
```

Use `--client mariadb`, or a quoted full path to the installed executable, as appropriate. The host defaults to 127.0.0.1 and port to 3306; override with `--host` / `--port`. The scripts target `movie_industry_db`. To rename it, change the database name in the SQL files and runner's database argument together.

`create_database.sql` contains the mysql/mariadb client directive `SOURCE sql/schema.sql`, not server SQL. The runner expands it locally and sends one ordinary SQL batch, so a creation error stops processing consistently in both clients. For GUI tools without SOURCE support, execute CREATE DATABASE/USE followed by schema.sql; use the batch runner for data import. Creation deliberately fails if the database exists, and schema.sql fails if tables exist. There is no automatic DROP, reset or reuse of an unknown schema. DDL can partially apply before an error; inspect it before a deliberate retry.

Bulk loading can turn data errors into warnings: MySQL LOCAL has IGNORE-like behavior, and MariaDB documents relaxed strict-mode behavior for LOCAL. Each load therefore captures diagnostics and affected rows, prints available warnings and checks the expected count. Any diagnostic or mismatch deliberately collides with the temporary guard's primary key. With the supplied batch runner, that error exits the client and rolls back the one InnoDB transaction. All nine tables must initially be empty. Do not use an interactive SOURCE, `--force`, or a GUI that continues after errors. Sources: [MySQL loading behavior](https://dev.mysql.com/doc/refman/8.0/en/load-data.html), [MariaDB LOCAL behavior](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/load-data-into-tables-or-index/load-data-infile), [MySQL client error option](https://dev.mysql.com/doc/refman/8.0/en/mysql-command-options.html).

All nine loads commit together only after every guard passes. This favors consistency over a shorter transaction; reserve sufficient disk and allow a failed large transaction time to roll back. Use the database exclusively during the initial import. After an error, inspect the warning/output and verify table counts before retrying; do not bypass the guard. The validation script reports actual values and expected values for inspection; a successful SQL exit alone does not assert that those reported values match.

## Validation performed without a database

- All 23 unit tests passed: existing ETL/schema checks plus numeric precision, CSV edge cases, lossless escaping, NULL-like text, booleans/dates, import order/columns/counts and batch-runner behavior.
- All nine transport files were prepared from the current cleaned CSVs. Every numeric, ID, date and boolean value passed preparation validation.
- The creation batch and post-import queries were checked with SQLGlot's MySQL parser. LOAD DATA LOCAL and GET DIAGNOSTICS are outside that parser's supported grammar here; import statements were checked against official syntax and static contract tests instead. This is not a live server syntax or enforcement test.
- All **5,544,613 transport rows** passed a field-by-field round-trip comparison against their processed CSV records, with only the explicit boolean/NULL representation changes. All ten processed CSV SHA-256 hashes remained unchanged, including the NoSQL source file.
- The existing full-file validation passed: unique movie/lookup IDs, unique lookup names, unique junction pairs, all eight FK-style references, and matching Movie/NoSQL-source ID sets. No ETL rerun or processed-file rewrite was necessary.

Run the regression suite again with `python -m unittest discover -s tests -v`. MongoDB, frontend, analytics and ML remain outside this stage.
