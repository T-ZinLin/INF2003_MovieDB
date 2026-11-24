# MovieDB: SQL vs NoSQL technical comparison

Stage **4E-1**, 13 November 2026. Implementation evidence takes precedence over
historical proposals. This document supports the report and demonstration; it
adds no application feature. **L** = new read-only checks, **H** = historical
measured/verified evidence, **C** = inspected implementation. Sources are linked
throughout and indexed in section 10.

## 1. Executive Summary

MovieDB uses **MySQL for relational discovery, industry analytics and authoritative
demo writes**, and **MongoDB for movie-oriented profile retrieval and a versioned
demo projection**. Both imported stores represent the same 1,499,494-movie snapshot;
MongoDB additionally preserves keyword text and source/parse provenance. This count
was checked during the preceding recovery, not rescanned for this comparison. [H: recovery](live_integration_recovery.md)

The strongest justification is a deliberate division of responsibilities: SQL
constraints and indexed joins support structured questions; an embedded MongoDB
movie document supplies the profile in one identity lookup. This is an architectural
choice, **not proof that SQL cannot serve profiles or MongoDB cannot run analytics**.
Both engines have implemented ranking/aggregation examples. Maintaining two stores
adds duplication, deployment dependencies and explicit reconciliation work.

New checks confirm matching Inception associations and identical top-20 ranking
values/order across engines. Historical experiments demonstrate the value of
workload-specific indexes within each engine; their timing methods do not support
a cross-engine speed claim. [L: captured evidence](stage4e1_readonly_evidence.json)

## 2. Architecture Overview

| Responsibility | Actual component / store | Boundary |
| --- | --- | --- |
| Title search, genre/date filters, rankings | `app/movies.py`, `filters.py`, `rankings.py`; MySQL `movie_industry_db` on 3306 | Read-only imported catalogue |
| Five web analytics dashboards | `app/analytics.py`; MySQL views and equivalent SELECT rewrites | Results computed on submission; no Mongo pipeline powers these pages |
| Full imported movie profile | `app/profiles.py`; MongoDB `movie_industry_db.movies` on 27017 | One `_id` lookup; no SQL query or runtime lookup join |
| Shared demo fields and revision registry | MySQL `movie_demo.Movie`, `Demo_Movie_State` on 3306 | Separate schema, restricted writer/sync accounts and procedures |
| Demo profile / deletion tombstone | MongoDB `movie_demo.demo_profiles` on authenticated 27018 | Separate Mongo process, collection-scoped credentials |
| Comparative Mongo search and analytics | `mongodb/queries/`, `mongodb/aggregations/` | Implemented, verified standalone scripts; not live dashboard routing |

```mermaid
flowchart LR
    UI[Flask catalogue pages] --> SQL[(MySQL imported catalogue)]
    UI --> PROFILE[Profile by movie ID]
    PROFILE --> MONGO[(MongoDB imported movies)]
    FORM[Demo forms] --> TX[MySQL transaction]
    TX --> DEMO[(Demo movie and revision registry)]
    DEMO --> SYNC[Explicit projection and retry]
    SYNC --> DOC[(MongoDB demo profile or tombstone)]
    DOC --> ACK[Separate SQL acknowledgement]
    ACK --> DEMO
```

The ID connects discovery results to document profiles; titles are not identities.
The imported catalogue is a frozen snapshot, **not continuously replicated between
engines**. The demo synchroniser targets only demonstration records. The final
separate-store design supersedes earlier shared-schema migration proposals.
[C: routes](../app/routes.py), [C: activation](../app/demo_setup.py),
[C: deployed design](stage4d4_separate_demo.md)

## 3. Data Model Comparison

| Concern | MySQL implementation | MongoDB implementation / trade-off |
| --- | --- | --- |
| Retrieval unit | `Movie` plus four lookup and four junction tables | One movie document with attributes, nested `ratings`/`financials`, four association arrays and source metadata |
| Many-to-many associations | `Genre`, `Production_Company`, `Country`, `Language`; corresponding `Movie_*` junctions | Arrays of `{genre_id/company_id/country_id/language_id, name}` embedded in each movie |
| Integrity | Nine PKs, eight FKs, four unique lookup-name constraints, 17 CHECKs; junction composite PKs reject duplicate links | Unique `_id`, strict/error JSON Schema validator, typed required fields; loader additionally verifies cross-file identities, label resolution and distinct association IDs |
| Label maintenance | One lookup row per cleaned label; FK actions are `RESTRICT` | Names duplicated across movies; correcting a shared label requires updating its embedded copies |
| Optional information | Nullable scalar columns; no keyword entity or parsing-provenance columns | Optional `keywords.source_text` and `source.company_parse`; raw association text retained alongside accepted links |
| Query result shape | Rows/scalars; joins return association rows | Nested document/array shape closely matches the profile page |

The current catalogue really has **nine base tables, five views and 25 physical
indexes**. Its Movie table still has the original 19 columns; the demo ownership
marker is in the separate demo schema. These counts exclude demo objects.
Mongo's live strict validator matches `load_mongodb.schema()`. Thus this is a
**validated document model**, not an unrestricted bag of fields. `uniqueItems`
compares complete array elements; the stronger distinct-ID and source-resolution
checks are loader responsibilities, not Mongo foreign keys.
[L: metadata](stage4e1_readonly_evidence.json), [C: SQL schema](../sql/schema.sql),
[C: loader](../src/database/load_mongodb.py)

Names represent source-derived labels, not necessarily verified entities. Company
IDs are project surrogate IDs, not official TMDB company IDs. Only accepted
SAFE/HEURISTIC company links are embedded; ambiguous strings retain provenance
without invented links. Country labels do not establish company headquarters.
Spoken-language labels remain separate from the original-language code. Keywords
are preserved **as one string**, not a parsed keyword taxonomy. An empty company
array means no accepted links, not proof of no production company.
[C: `build_document`](../src/database/load_mongodb.py),
[H: full import validation](stage3cb_mongodb_import_results.json)

Missing-value and precision rules matter to both models:

- Unknown optional scalars become SQL NULL / BSON null; absent optional keyword
  or parse sections are distinct from null. Association arrays are present and
  may be empty. Literal text such as `None` remains text.
- ETL treated unknown financial/runtime zeros as null; valid rating/count/popularity
  zeros remain zero. This analytical cleaning policy is not identical to every SQL
  CHECK: the catalogue's nonnegative constraints can allow zero.
- SQL uses `DECIMAL(5,3)` ratings and `DECIMAL(20,16)` popularity; Mongo constructs
  Decimal128 from decimal strings. Amounts/IDs use SQL unsigned integers versus
  signed BSON Int64, so the loader checks width. Demo IDs deliberately fit both.
- SQL `DATE` maps to BSON Date at midnight UTC. Queries/display use UTC to preserve
  the date. This does not imply that the source supplied a release time of day.
- Averages exclude unknown values but include valid zero. Financial pipelines guard
  all-unknown sums explicitly; zero must not substitute for an unknown total.

[C: schema](../sql/schema.sql), [C: conversion and validation](../src/database/load_mongodb.py),
[C: aggregate semantics](../mongodb/aggregations/README.md)

## 4. Query and Indexing Comparison

### E1 — Retrieve associated metadata: equivalent values, different shapes

A bounded read-only evidence query retrieves one movie's genres:

```sql
SELECT g.genre_id, g.name
FROM Movie_Genre AS mg
JOIN Genre AS g ON g.genre_id = mg.genre_id
WHERE mg.movie_id = %s
ORDER BY g.genre_id;
-- Bound value: 27205
```

The SQL junction primary key begins with `movie_id`; lookup primary keys resolve
labels. Mongo's already-loaded `movie['genres']` contains those same ID/name pairs.
For Inception the new check matched **all four association arrays** to separate
SQL joins: three genres, three companies, two countries and four languages.
The queries avoid multiplying independent association dimensions together.
[L: `point_association_comparisons`](stage4e1_readonly_evidence.json)

This demonstrates normalised versus embedded retrieval, not a latency comparison.
SQL centralises relationship integrity; Mongo avoids assembling these arrays during
a profile request at the cost of repeated label names. The evidence SQL is an
inspection query, **not a new SQL-backed profile route**.

### E2 — Structured discovery: actual application SQL

`TITLE_PREFIX_QUERY` binds an escaped literal prefix and limit:

```sql
SELECT /*+ MAX_EXECUTION_TIME(2000) */
       m.movie_id, m.title, m.release_date,
       m.vote_average, m.vote_count, m.popularity
FROM Movie AS m
WHERE m.title LIKE %s ESCAPE '='
ORDER BY m.title ASC, m.movie_id ASC
LIMIT %s;
```

`search_movies` escapes `=`, `%` and `_`, appends `%`, and caps output at 20;
blank input does not connect. The new estimated plan for `Inception%` uses
`idx_movie_title` range access without filesort. This is prefix search, not arbitrary
substring/full-text search. [C: service](../app/movies.py), [L: plan](stage4e1_readonly_evidence.json)

Genre/date filtering joins `Genre → Movie_Genre → Movie`, selects a stable genre ID,
excludes null dates, adds optional inclusive-start/exclusive-end date predicates,
and orders date/ID descending. The current planner chooses Genre PK, the reverse
`(genre_id,movie_id)` junction index and Movie PK lookups, followed by filesort.
Merely having a date index does not mean it is used. The equivalent Mongo script
filters `genres.genre_id` and `release_date`; its retained multikey
`(genres.genre_id ASC, release_date DESC, _id DESC)` index supports the observed
order without a blocking sort. Stage 3D-A verified matching values/order for the
same genre/date parameters; 4E-1 rechecked plans, not that broad SQL execution.
[C: filter service](../app/filters.py), [C: Mongo query](../mongodb/queries/movies_by_genre_date.js),
[H: equality evidence](stage3da_mongodb_query_results.json)

Mongo title search is a **non-equivalent semantic comparison**: its escaped anchored
case-insensitive regex and binary title ordering do not reproduce MySQL's
`utf8mb4_unicode_ci` matching/order. Historical `Star` top-20 outputs shared no IDs,
so their elapsed times must not be compared as equal-result work. No Mongo title
index is currently retained. Regex does not gain collation-aware matching from a
case-insensitive index. [H: query evidence](stage3da_mongodb_query_results.json),
[MongoDB regex reference](https://www.mongodb.com/docs/v8.0/reference/operator/query/regex/)

### E3 — Complete movie profile: architectural evidence

The live profile service executes exactly this operation inside a three-second
driver timeout, after validating the positive signed-Int64 ID:

```python
get_mongodb().movies.find_one({"_id": Int64(identity)}, max_time_ms=2000)
```

The new planner result uses `_id_` (`EXPRESS_IXSCAN`). One returned document supplies
story, ratings, finances, accepted associations and optional provenance; the
Inception document measured 2,107 BSON bytes in this read. This is one example,
not an average size. The route does not use `$lookup`, SQL joins or multiple Mongo
queries. Embedded metadata is convenient for this access pattern, but no equivalent
full SQL profile endpoint has been timed. [C: service](../app/profiles.py),
[C: profile tests](../tests/test_app_profiles.py), [L: profile evidence](stage4e1_readonly_evidence.json)

### E4 — Rankings and industry analysis

The top-rated SQL query requires rating ≥ `0.000` and votes ≥ 100, orders rating
DESC / votes DESC / ID ASC and returns 20 rows. Mongo's standalone query uses the
same predicates/order on nested rating fields and `_id`. **New live reads matched
all six projected fields and row order exactly**. Both current plans select their
rating/votes/ID composite without a blocking sort. Vote count is not the leading
key, so this does not imply only 20 index entries need examination.
[C: rankings](../app/rankings.py), [C: Mongo ranking](../mongodb/queries/top_rated_movies.js),
[L: equivalent results](stage4e1_readonly_evidence.json)

Highest revenue uses positive revenue and revenue/ID descending, without requiring
a known budget. MySQL currently selects its existing revenue index without filesort;
Mongo retains `(financials.revenue DESC, _id DESC)`. Historical results matched;
4E-1 did not rerun a revenue comparison. [C: ranking services/scripts](../mongodb/queries/highest_revenue_movies.js),
[H: equality evidence](stage3da_mongodb_query_results.json)

All five Mongo aggregation pipelines are implemented, but the **web reports use SQL**:

| Report | Actual web implementation | Mongo comparative implementation |
| --- | --- | --- |
| Genre/year | `v_genre_year_analytics`, filtered by genre/year | Early document `$match`, `$unwind` genres, element filter, `$group` by ID/UTC year |
| Company | Count/rank company links first, then join Movie details only for five selected companies | Unwind accepted companies, group counts/dates/popularity/eligible ratings, sort/limit |
| Financial/year | `v_financial_year_analytics`; explicit known/missing and positive-pair populations | Decimal conversion, grouped sums/averages and guarded null outputs |
| Country and spoken language | Count-first base-table rewrites; existing popularity/date indexes are explicitly selected for detail reads | One relevant array unwound per pipeline, then grouping and ranking |

[C: current SQL](../app/analytics.py), [C: reference views](../sql/views/analytics_views.sql),
[C: Mongo pipelines](../mongodb/aggregations/README.md)

Neither design joins/unwinds all four association dimensions together: that would
multiply counts. Multi-label group totals are not distinct-movie totals. Rating
means use eligible movies with ≥100 votes; financial ROI is the mean of per-movie
positive-pair ratios, not a ratio of totals or audited profit. Independent known
budget/revenue totals have different populations. SQL LEFT JOINs can retain unused
lookup labels; embedded-only Mongo cannot produce labels with no movie association.
Historical comparisons required exact counts, IDs, dates and order, with documented
tolerances for decimal averages/ratios. [C/H: aggregation contract and verification](../mongodb/aggregations/README.md)

## 5. CRUD and Consistency

### E5 — One authoritative write followed by a recoverable projection

Demo CRUD edits **only title, release date, budget and vote average**. It does not
edit imported movies, labels, genre links or Mongo-only metadata. Separate stores
protect the analytical snapshot and preserve the accepted import/identity rules.
The SQL demo has two tables and two views; it does not replicate the catalogue's
nine-table relationship graph. Its durable registry intentionally survives deletion.
[C: final SQL definition](../sql/proposals/stage4d4_separate_demo.sql)

1. CSRF, loopback/host restrictions, signed create reservations and input validation
   guard the HTTP boundary. Runtime identities are separately checked on activation.
2. `DemoMovies._write` calls `demo_movie_write` inside `_transaction`. The restricted
   writer cannot directly change Movie or the registry. The procedure validates
   settings/ownership, locks the active state with `FOR UPDATE`, checks the submitted
   revision and changes the record plus registry together. Python commits success
   or rolls back failure; an unconfirmed COMMIT returns an uncertain outcome for
   readback, never automatic write replay. This uses normal MySQL transaction
   boundaries. [C: repository](../app/demo_movies.py),
   [MySQL transaction reference](https://dev.mysql.com/doc/refman/8.4/en/commit.html)
3. Only after SQL commit does the route attempt `DemoSync.sync_one`. Imported SQL
   IDs are checked by the write procedure; the HTTP create path and reconciler also
   check imported Mongo IDs. Imports must remain frozen/coordinated: these checks
   are not a distributed reservation across both catalogues.
4. `_project` inserts or conditionally updates one owned Mongo document. The update
   filter includes the observed revision/deletion state; dotted `$set`/`$unset`
   modifies shared fields while preserving unrelated metadata. It uses journalled
   `WriteConcern(w=1,j=True)`. Conditional single-document updates are atomic in
   MongoDB, but that does not encompass the SQL commit.
   [C: synchroniser](../app/demo_sync.py),
   [MongoDB atomicity reference](https://www.mongodb.com/docs/v8.0/core/write-operations-atomicity/)
5. A separate SQL `demo_sync_ack` transaction advances acknowledgement only for the
   still-current valid revision. The sync account is a trusted acknowledger; SQL
   itself cannot inspect whether Mongo stored the correct payload.

| Failure/window | Implemented behaviour and guarantee |
| --- | --- |
| Invalid or stale write | Reject/rollback; no silent overwrite of a newer revision |
| SQL commit reply lost | Outcome uncertain; read the reserved ID before another change |
| SQL committed, Mongo failed / process stopped before sync | Registry remains pending; SQL save is not reported as a confirmed Mongo profile |
| Mongo applied, SQL acknowledgement failed | Retry compares exact BSON types, values and field presence, then may acknowledge the matching revision |
| Concurrent newer SQL state | Old acknowledgement fails; refresh and project current state |
| Equal revision with different content / Mongo ahead / invalid owner | Report conflict; do not silently overwrite or adopt |
| Deletion / delayed old update | SQL registry and owned Mongo tombstone retain the version/ID; stale work cannot resurrect it |

This is **recoverable, explicitly reconciled convergence**, conditional on services
recovering, retries being invoked and conflicts being resolved. It is not immediate
cross-store consistency, exactly-once delivery, a distributed transaction, or a
bounded-lag guarantee. Routes attempt sync once after a write; retries and a bounded
`reconcile` method exist, but no continuously scheduled worker is configured.
Unacknowledged or mismatched active profiles are withheld by `visible_profile`.
Even a successful verification is a point-in-time read, not a cross-store snapshot.
The pending-revision sweep alone cannot detect arbitrary corruption of an already
acknowledged document. [C: synchroniser](../app/demo_sync.py), [C: route states](../app/demo_ui.py)

**Evidence boundary:** the preceding live recovery created, updated and deleted
record `5192946440950263783` at acknowledged revisions 1/2/3 and verified transaction
isolation/rollback, stale forms and retry. This stage only re-read its matching
revision-3 tombstones; no new CRUD writes occurred. Earlier disposable native tests
cover outage, acknowledgement failure, races and lost COMMIT replies; fixture tests
cover edge contracts. Do not present every failure case as newly reproduced on the
persistent stores. [H: live recovery](live_integration_recovery.md),
[H: native transaction evidence](stage4d1_database_verification.md),
[H: native sync evidence](stage4d2_demo_sync.md), [L: tombstone read](stage4e1_readonly_evidence.json)

## 6. Performance Evidence and Limitations

The following are **historical within-engine observations**, not a league table.
Raw local logs and the Mongo measurement runner were inspected; captured MySQL
query text and the reviewed Mongo search hashes match current sources. The Mongo
genre baseline hash differs because the documented prefilter was then added.
The extracted measurements/methods are retained in the new evidence JSON.

| Experiment | Historical mean before → after | Supported interpretation |
| --- | --- | --- |
| MySQL top-rated composite, 31 Oct | 6,324.50 → 4.78 ms | Two `EXPLAIN ANALYZE` runs per phase, after one fetch warm-up; scan/filesort replaced by ordered index access, same results |
| Mongo top-rated composite, 3 Nov | 1,089.200 → 0.744 ms | Two ordinary client fetches per phase after warm-up; separate explain changed from 1,499,494 documents to 20 documents / 132 keys |
| Mongo genre-trends prefilter, 3 Nov | 2,501.796 → 130.799 ms | Same output; reduced examined documents to 13,041 using the retained genre/date index; both predicate placement and index access matter |
| Mongo experimental title index, 3 Nov | 810.675 → 670.046 ms | 17.35% reduction failed the predefined 20% retention criterion; 986,914 keys examined; index removed |

[H: MySQL methods/results](stage2c_performance.md),
[H: Mongo methods/results](stage3dc_mongodb_performance.md),
[reviewed extracts](stage4e1_readonly_evidence.json)

The SQL company rewrite also reduced work by counting associations before fetching
details: its historical plan read 887,215 links and 16,252 Movie details for the
selected five companies. The original 10-second interrupted execution was incomplete,
not a completed baseline from which to calculate a speedup. Mongo company grouping
still scanned the catalogue and spilled three times in one historical explain.
These are different algorithms/result-fetch shapes, not a controlled engine contest.

Limits on interpretation:

- MySQL measured instrumented root-iterator times; Mongo measured client fetching
  and decoding separately from explain. Do not divide their reported times.
- Historical MySQL buffer pool was 128 MiB, Mongo cache 2 GiB; cache warming,
  index construction, run order and storage layouts differed. Two timed runs do
  not establish stable latency distributions, throughput or concurrent-user capacity.
- A `LIMIT 20` bounds output, not input work. Broad aggregation can scan/group the
  whole population; an explain estimate is not an observed row count or elapsed time.
- Historical Stage 3D-A/B single fetches were correctness observations. SQL
  country/language examples hit a 30-second cap and were compared to earlier verified
  SQL results. **Current web country/language queries are later rewrites**; those
  old timeouts do not establish their current latency.
- Indexes consume space and require write maintenance. Historical allocated index
  sizes use different engine accounting and are not directly comparable RAM costs.
- Existing evidence supports equal-result comparisons for rankings/genre filters
  and qualified aggregate comparisons. A future latency study would need matching
  semantics, projections, limits, precision, topology, cache policy and repeated
  ordinary fetches. No such benchmark was authorised or run here.

New work was limited to metadata, four point-association joins, one profile,
one bounded title search, an indexed top-20 comparison, planner-only explains and
demo-state reads. No `EXPLAIN ANALYZE`, full-catalogue benchmark/count scan, pipeline
rerun, service restart, index change or data write occurred. Metadata/point evidence
is not full-dataset equivalence proof. [L: scope and captured plans](stage4e1_readonly_evidence.json)

## 7. Trade-offs and Lessons Learned

- **Model the workload:** normalised labels/junctions suit reusable relational
  questions and central integrity; bounded embedded associations suit the movie
  profile. Neither choice makes the other engine incapable of that workload.
- **Preserve meaning:** exact decimals, null/zero distinctions, stable label IDs,
  UTC dates and company uncertainty matter more than superficially similar output.
  Comparing title-query speed before agreeing collation semantics would mislead.
- **Optimise measured work:** sort-compatible indexes and early selective filters
  helped; a title index that missed its retention criterion was removed. Small
  result sets do not prove cheap queries.
- **Budget for duplication and recovery:** two stores improve this project's
  demonstration of distinct techniques but require two Mongo runtimes, SQL accounts,
  consistent import snapshots, version checks and operator-visible recovery.
  The resolved service outage showed that those dependencies are operational costs.
- **Keep capability claims bounded:** MovieDB uses Mongo validators, embedding,
  multikey indexes, aggregation and atomic single-document projection. It does not
  implement Mongo multi-document transactions, change streams, sharding, Atlas
  Search, automatic catalogue replication or a Mongo-only metadata editor. No
  high-availability/failover guarantee was demonstrated by these local standalone stores.

These are implementation trade-offs, not claims of innovation or universal superiority.
The precise assessment brief/rubric was not supplied in this stage; alignment below
uses the user's stated criteria and does not claim independent rubric verification.

## 8. Report-Ready Summary

MovieDB combines a normalised MySQL catalogue with movie-oriented MongoDB documents.
MySQL's nine tables, primary/foreign keys and junction constraints preserve structured
relationships, while parameterised searches, joins, rankings and grouped analytics
support industry questions. MongoDB embeds accepted genres, companies, countries and
languages with ratings, finances and source provenance, allowing the profile page
to retrieve one complete document by ID. Its strict validator and loader checks
preserve types and data meaning despite optional fields.

Read-only verification found identical Inception associations and equivalent top-20
ranking results across both engines. Historical indexing experiments improved each
engine's workload, but differing timing methods and cache settings prevent a fair
cross-engine speed claim. Demonstration CRUD is isolated from imported data: MySQL
commits the authoritative record and revision, then application logic projects the
shared fields to MongoDB and acknowledges that version. Revision checks, retries and
delete tombstones support recovery; the two writes are not one atomic transaction.
The design therefore demonstrates complementary modelling and querying techniques,
with duplication and reconciliation as explicit costs.

For the ten-page report, prioritise this summary, the architecture diagram, one
query/plan pair and the consistency sequence. Keep full index inventories and raw
plans in supporting evidence rather than copying this whole document into the report.

## 9. Presentation-Ready Findings

| Finding | Suggested existing evidence / demonstration | Assessment connection |
| --- | --- | --- |
| One identity connects two useful models | Search Inception in MySQL, open its Mongo profile, show the matching association arrays | Relational/non-relational design and working application |
| Integrity and flexibility coexist | Nine-table relationship graph beside the strict validated document and optional provenance | Constraints, embedding and accurate data modelling |
| Index order follows the question | Show current rating composite plans and matching top-20 IDs; label historical improvements as within-engine | SQL/NoSQL querying and indexing |
| Analytical meaning must match | Explain single-dimension grouping, ≥100-vote rating eligibility and null financial cohorts | Joins, aggregates, precision and technical understanding |
| A saved record is not automatically synchronised | Show the existing recovery evidence and acknowledged revision-3 tombstone; explain SQL commit → Mongo projection → SQL acknowledgement | Transactions, partial failures and recovery |

Use the recorded live CRUD evidence for preparation; this stage did not authorise
another write demonstration or produce slides/video. Avoid “Mongo is faster”,
“schema-free”, “all dashboards query both engines” and “atomic dual write”.

## 10. Evidence References

| Evidence | Relevant files / objects | What it supports |
| --- | --- | --- |
| New read-only capture (L) | [stage4e1_readonly_evidence.json](stage4e1_readonly_evidence.json) | Versions, schema/index metadata, strict validator equality, parameterised plans, association/ranking equality, tombstone state, reviewed historical extracts and source hashes |
| Relational catalogue (C/H) | [schema.sql](../sql/schema.sql), [relational design](relational_schema.md), [import results](stage1cb_import_results.json) | Nine tables, FKs/checks, datatypes, collation and imported population; historical notes in design docs are not current status |
| Document construction (C/H) | [`build_document` / `schema`](../src/database/load_mongodb.py), [loader guide](mongodb_loader.md), [published import verification](stage3cb_mongodb_import_results.json) | Actual BSON construction, validator, provenance and full snapshot checks; supersedes the proposal status in the original document-model design |
| Live services (C) | [search](../app/movies.py), [filters](../app/filters.py), [rankings](../app/rankings.py), [profile](../app/profiles.py), [analytics](../app/analytics.py), [routes](../app/routes.py) | Which engine actually executes each feature and how results are bounded |
| Comparative queries (C/H) | [SQL queries](../sql/queries/), [SQL views](../sql/views/analytics_views.sql), [Mongo queries](../mongodb/queries/README.md), [Mongo aggregations](../mongodb/aggregations/README.md), [query results](stage3da_mongodb_query_results.json), [aggregate results](stage3db_mongodb_aggregation_results.json) | Equivalence, collation differences, aggregate populations/tolerances and timeout provenance |
| Index/performance history (H) | [Stage 2C](stage2c_performance.md), [Stage 3D-C](stage3dc_mongodb_performance.md), [retained Mongo definitions](../mongodb/indexes/create_indexes.js) | Verified historical methods, plans, retention decisions and limitations; setup script was inspected, not executed |
| Raw measurement review (H) | Local ignored `data/audit/stage2c_index_experiment.log`, `stage3dc_measure.py.log`, corresponding rating/title/genre before/after logs, and company baseline log | Source correspondence, actual run values, instrumented versus ordinary-fetch distinction and spill evidence; portable extracts retained in new JSON |
| Final demo architecture (C) | [separate SQL definition](../sql/proposals/stage4d4_separate_demo.sql), [activation](../app/demo_setup.py), [`_transaction` / `_write`](../app/demo_movies.py), [`_project` / `_matches` / `_ack` / `visible_profile`](../app/demo_sync.py), [HTTP flow](../app/demo_ui.py), [validator](../mongodb/validators/demo_profiles.json) | Final isolated stores, least privilege, commit/rollback, revision checks, recovery and tombstone semantics |
| Live and native verification (H) | [recovery runbook](live_integration_recovery.md), [transaction verification](stage4d1_database_verification.md), [sync verification](stage4d2_demo_sync.md), [separate-store verification](stage4d4_separate_demo.md) | Persistent live smoke test versus earlier disposable failure experiments; earlier shared-schema proposals must not be presented as current deployment |
| Automated boundary evidence (C/H) | [profile tests](../tests/test_app_profiles.py), [demo repository tests](../tests/test_app_demo_movies.py), [sync tests](../tests/test_app_demo_sync.py), [HTTP tests](../tests/test_app_demo_ui.py), [schema tests](../tests/test_schema.py), [loader tests](../tests/test_mongodb_loader.py) | Inspected regression contracts; 122 application tests passed during preceding recovery, not rerun solely for this documentation stage |

Remaining evidence gaps are explicit: no controlled cross-engine benchmark, no timed
SQL implementation of the complete profile, no new full-catalogue equivalence scan,
and no new persistent-store fault injection. None is required to support the
architectural conclusions. Future measurement or assessment-material verification
requires a separately scoped task. **Stop after Stage 4E-1; no 4E-2/3/4 work, commit
or push has been performed.**
