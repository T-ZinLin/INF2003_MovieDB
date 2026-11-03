# MongoDB loader — Stage 3C-A

**Implemented and sample-tested, 2 November 2026; full import completed 3 November 2026.**
The published collection is **`movie_industry_db.movies`** with **1,499,494 documents**.
See [full-import validation/publication evidence](stage3cb_mongodb_import_results.json).
Do not rerun the completed import. The successful artifact is `data/mongodb/full02/`;
`movies_stage_full02` was renamed to `movies` only after validation. An initial
`full01` preparation was stopped before MongoDB writes because SQLite scanned all
company labels per movie. Ordering by the equivalent junction `label_id` fixed the
join plan; all eight existing tests passed again. Both work directories are retained.
Uses the [approved model](mongodb_document_model.md) and [Stage 3B environment](mongodb_setup.md).
Entry point: `src/database/load_mongodb.py`; dependency: existing PyMongo 4.19.0.
SQLite, CSV, hashing and all other tooling use Python's standard library.

## Preparation and loading

`prepare` reads the existing processed CSVs and company audit without modifying
them. It stores selected movie/source/audit rows, lookup labels and junctions in a
disk-backed SQLite file, then joins by IDs and emits documents in ascending movie
ID order, with associations sorted by stable lookup ID. It never assumes matching
CSV row positions. The default is the first **100 retained movie records** in the
snapshot; explicit movie IDs are supported. Samples are capped at 10,000 movies.
Sample preparation scans complete input files to locate associations and detect
duplicate selected keys, but constructs BSON only for selected movies.

SQLite uses a 32 MiB page cache and disk temporary storage. Python retains a row,
one movie's associations and a bounded insertion batch, rather than the catalog.
All lookups are kept on disk; only sample membership IDs are kept in a small set.
The work directory contains `joins.sqlite`, `documents.bson`, `manifest.json` and
per-attempt `load_*.json` reports. Keep these together. Default documented locations
under `data/mongodb/` are ignored by Git.

Preparation rejects duplicate selected identities/links, missing source rows,
unresolved lookup IDs, source-title/overview/genre mismatches, inconsistent company
audits, AMBIGUOUS company links, invalid scalars, numeric overflow/inexact Decimal128,
and BSON documents over 16 MiB. It preserves nulls, literal null-like strings,
raw source whitespace, unsplit ETL keyword text and UTC dates. Full mode checks all
movie/source identity sets and junction foreign keys; sample checks cover selected
movies plus lookup integrity, not full-catalog document validity.

Each input's exact bytes are SHA-256 fingerprinted while reading. File-change and
ETL-lock checks reject a changing snapshot. BSON is fingerprinted too. A fresh work
directory is required; only a completed `READY` preparation can be loaded. Do not
edit a prepared artifact or run ETL while preparing it.

`load` verifies the prepared fingerprint, creates a **new** collection with BSON
type validation, and inserts ordered batches (default 500 documents, approximately
8 MiB encoded per batch; an individual larger valid document is sent alone).
Writes use acknowledged, journaled write concern. No custom MongoDB index is made;
only the automatic `_id` index exists. The URI comes from `MONGODB_URI`, defaulting
to `mongodb://127.0.0.1:27017/?directConnection=true`; it is never saved in reports.
After a future fresh import is validated and published as `movies`, run the separate
[retained-index setup](../mongodb/indexes/README.md). The current published collection
already has these indexes; the loader itself does not manage them.

## Commands (PowerShell, from repository root)

Prepare the five representative movies in a **new** directory:

```powershell
& .\.venv\Scripts\python.exe src/database/load_mongodb.py prepare --work-dir data/mongodb/stage3ca-sample --movie-ids 27205 37247 466282 524087 1453660
```

That directory already exists from this stage; reuse it for loading, or choose a
different directory name to repeat preparation. Load a sample manually into a
fresh scratch collection:

```powershell
& .\.venv\Scripts\python.exe src/database/load_mongodb.py load --work-dir data/mongodb/stage3ca-sample --database inf2003_scratch_stage3ca --collection movies_sample_review01 --batch-size 2
```

Sample writes require an `inf2003_scratch*` database and a `movies_sample_*`
collection. The manual command leaves its sample collection for review. To repeat
the automated verification (creates and cleans its own unique scratch collection):

```powershell
& .\.venv\Scripts\python.exe -m unittest tests.test_mongodb_loader -v
$env:INF2003_MONGODB_SAMPLE_TEST = '1'
& .\.venv\Scripts\python.exe -m unittest tests.test_mongodb_live_sample -v
Remove-Item Env:\INF2003_MONGODB_SAMPLE_TEST
```

The live test is skipped by ordinary test discovery. `INF2003_MONGODB_SAMPLE_DIR`
can point it at another prepared directory containing the same five movies.

**Full-load command pattern — historical example, not a command to rerun:**

```powershell
& .\.venv\Scripts\python.exe src/database/load_mongodb.py prepare --full --expected-count 1499494 --work-dir data/mongodb/full01
& .\.venv\Scripts\python.exe src/database/load_mongodb.py load --allow-full --work-dir data/mongodb/full01 --database movie_industry_db --collection movies_stage_full01
```

Full preparation and full insertion require separate explicit flags. Full insertion
requires a `movies_stage_*` name. The loader never writes directly to `movies`,
overwrites even an empty existing collection, drops collections or promotes staging
to production. Any future authorised import must use fresh names and review all-row
validation, available disk space and the completed staging load before publication.

## Failure and retry policy

On a failed batch, stop immediately. Reports record fully acknowledged document
counts and the pending batch's first/last ID and size. Some pending writes may have
succeeded; do not interpret the acknowledged count as the exact stored count.
No automatic write retry, upsert, skip-duplicates or in-place resume is performed.
A crash can leave a `LOADING` report: treat it as incomplete, never published.
After investigating the failure, reuse the unchanged `READY` BSON with a **new**
collection name, or prepare a new artifact if inputs/conversion changed. Partial
collections remain for inspection and require deliberate cleanup. This simple
restart policy costs disk/time on a failed full load, but avoids uncertain resumes
and leaves existing data intact. No cross-batch transaction is claimed.

## Results

**Seven offline tests and one live five-movie test passed.**

| Movie ID | Case checked |
| --- | --- |
| 27205 | Inception: entire document equals the approved Extended JSON example, including all embedded associations |
| 37247 | The Graduate: HEURISTIC company suffix repair and accepted company labels preserved |
| 466282 | To All the Boys I've Loved Before: both financial values remain BSON null |
| 524087 | Dear Ex: AMBIGUOUS raw company field/status retained with no company links |
| 1453660 | The Impossible Choice: popularity remains exactly `0.1928571428571428` as Decimal128 |

Live batches of 2/2/1 verified Int64 identities/finances, decimals, UTC dates, source
text and association uniqueness. Duplicate IDs and incorrect Int32 identities were
rejected; reloading the existing namespace was refused without changing its five
records. The resulting expected `FAILED` guard-test report is not a data failure.
The unique scratch collection was cleaned up. Offline fixtures also checked
shuffled rows, literal `NA`/`None`/`null`, multiline/raw whitespace, missing optional
fields, year 0001 dates, corrupt artifacts and a simulated failed second batch.

All ten processed-file fingerprints matched the existing datatype-review baseline.
**No genuine data or BSON conversion issue was found in the sample.** These were
Stage 3C-A results; Stage 3C-B subsequently completed full-catalog validation and
publication as recorded above. MySQL, ETL outputs and SQL were untouched.
