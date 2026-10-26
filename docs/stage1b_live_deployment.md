# Stage 1B local schema deployment and verification

Status: **Stage 1B passed on 26 October 2026, 15:14 SGT.** The user executed the
runner in their authenticated local PowerShell; its saved report was reviewed by
the assistant. The database and all nine tables now exist. All tables are empty
after test cleanup. See [the live results](stage1b_live_results.json).

## Verified live results

- MySQL Community Server 8.4.13, TCP port 3306; sufficient deployment/test privileges.
- InnoDB is the default engine and supports transactions, XA and savepoints.
- 16,384-byte InnoDB pages, dynamic row format and InnoDB strict mode enabled.
- Server/connection character set utf8mb4; default collation utf8mb4_0900_ai_ci.
  The actual schema correctly overrides this with utf8mb4_unicode_ci for Movie
  and utf8mb4_bin for lookup/junction tables and lookup label columns.
- Server SQL mode: ONLY_FULL_GROUP_BY, STRICT_TRANS_TABLES, NO_ZERO_IN_DATE,
  NO_ZERO_DATE, ERROR_FOR_DIVISION_BY_ZERO, NO_ENGINE_SUBSTITUTION. Test connections
  use the explicit STRICT_ALL_TABLES/date modes recorded in the runner.
- Foreign-key and uniqueness checks enabled; all 17 SQL CHECK constraints enforced.
- autocommit=1, innodb_flush_log_at_trx_commit=1, sync_binlog=1 and
  lower_case_table_names=1. Metadata comparison accounts for Windows table-name
  casing; label-value case sensitivity was separately tested.
- Created with create_database.sql and the unchanged schema.sql. Exact metadata
  match: 9 tables, 35 columns, 9 PKs, 8 FKs, 4 unique name indexes, 17 CHECKs and
  24 physical indexes, including FK actions and index column order.
- All 43 recorded live checks passed: 13 CHECK-error cases, 4 unsigned-range
  rejections, 8 FK violations, 4 duplicate-name rejections, 9 duplicate-PK
  rejections, case-sensitive identities, scalar/Unicode round-trips, rollback,
  commit visibility across connections and committed-fixture cleanup.
- The four negative unsigned-value tests reject at datatype validation (error
  1264), before their nonnegative CHECK predicates. They are not reported as
  direct CHECK-violation tests. CHECK errors in the other cases were 3819;
  FK errors were 1452 and duplicate-key errors 1062.
- All nine final row counts are zero. Processed/transport fingerprints remained
  unchanged; no ETL or full bulk import was run.

## Stage 1C boundary

The schema is ready for the next stage, but bulk import has not been validated.
Server LOCAL INFILE is **OFF** and client LOCAL loading was disabled throughout
Stage 1B. No global settings changed. The existing LOAD DATA LOCAL workflow will
require server/client LOCAL permission in Stage 1C; explain/enable it only for
the approved import stage. A small loader conversion and intentional-error/
rollback test should precede the full load. The successful INSERT-based tests
do not prove LOAD DATA parsing, warning handling, import performance or full-data
reconciliation. Stage 1C has not started.

## Reusing the local runner

The user's PowerShell can see the configured `movie_stage1b` login path, while
the assistant's execution context sees a different, empty view of the default
login file. No password needs to be shared or copied. Run the standard-library
Python driver in the same local PowerShell that can see the login path:

```powershell
Set-Location -LiteralPath 'C:\UNI WORK\INF2003_MovieDB'
python -B src/database/verify_live_schema.py
```

The driver connects only to TCP 127.0.0.1:3306 using the configured login path.
It reads server settings and verifies prerequisites/privileges. If the database
is absent, it executes the existing `create_database.sql` workflow, expanding
its `SOURCE sql/schema.sql` through the existing helper. It never resets or
alters an existing database. An existing database must exactly match the schema
and have all nine tables empty before any fixture tests run.

The metadata comparison covers all columns (order, types, nullability, defaults,
collations), PKs, FKs and referential actions, CHECK clauses and enforcement, and
index names, column order, uniqueness, visibility and full-length BTREE keys.

Tests cover CHECK errors, unsigned bounds, all eight FKs, all nine PKs, four
unique label indexes, case-sensitive labels, exact decimals, dates, booleans,
NULLs, text and Unicode. Most fixtures are rolled back; expected SQL errors
terminate their connection, rolling back uncommitted fixtures. The COMMIT test
verifies visibility from separate connections and removes its three committed
rows in a `finally` block, using a unique run tag and exact ID predicates.
Final counts must be zero in all nine tables. No test transaction contains DDL.
Schema creation itself can partially succeed before a DDL error; such errors
are reported without an automatic reset or drop.

The result is written to `docs/stage1b_live_results.json`. A rerun replaces that
report, so preserve the current evidence if a future repeat is needed. It includes sanitized
configuration, metadata verification, each successful test, final counts and
input fingerprint preservation. Raw authentication errors, account grants and
credentials are not logged. A FAIL report must be reviewed before retrying.

LOCAL INFILE is disabled for these client connections, and its global setting
is only read. No LOAD DATA, bulk import, ETL run or dataset rewrite is performed.
The runner verifies the existing transport manifest and fingerprints before and
after the deployment/tests. LOAD DATA parsing/error behavior and full import
performance remain outside this run and must not be inferred from INSERT tests.

Offline regression checks include client error handling, credential redaction,
connection flags and Unicode SQL literals. These checks do not replace the live
test results. Run them with `python -B -m unittest discover -s tests -v`.
