# Stage 3D-C — MongoDB indexing and performance

Completed **3 November 2026 (Singapore)** on MongoDB **8.0.34**, using the existing
PyMongo **4.19.0** environment and `movie_industry_db.movies` (**1,499,494 movies**).
Three secondary indexes were retained; one unsuccessful title index was removed.
An equivalent early filter now lets genre trends reuse the genre/date index.

## Method and safeguards

The local server was stopped and restarted with its existing configuration/storage,
including the 2 GiB WiredTiger cache. Initial metadata showed only `_id_`, about
616.52 MiB collection storage and **54.56 GiB free disk**. Index builds were serial,
capped at 120 seconds; actual builds took 2.43–4.23 seconds. No movie writes,
reloads, MySQL operations, extra collections or configuration changes were made.

Initial `queryPlanner` explains covered all nine existing scripts. Each aggregation
received one bounded `executionStats` review; repeated measurements were limited
to four search-index candidates and the promising genre-trends change. Commands
were extracted from the actual JavaScript, preserving BSON constructors, filters,
projections, sort order, limits and `simple` collation; source hashes were recorded.

For each experiment: **one ordinary result-fetch warm-up, two timed ordinary
fetches, then one `executionStats` explain**, before and after. The same local
PyMongo connection was reused within each phase. No hints, forced cache flushes or
profiler changes were used. Existing server caps remained 10 seconds for search
and 30 seconds for aggregations, with a 45-second driver socket timeout. Retention
required unchanged output, automatic index use, and at least **20% and 50 ms**
mean fetch-time improvement, supported by reduced work and acceptable storage.

Measurements below are client fetch milliseconds, including decoding, **not**
mongosh startup time or explain timings. Cache state was not controlled between
phases; builds can warm data. Small samples and sub-millisecond client timings are
not latency guarantees. `explain` does not use or populate the normal plan cache,
which is why ordinary fetches were measured separately. [Explain behavior](https://www.mongodb.com/docs/manual/reference/explain-results/).

## Candidates and decisions

All indexes use binary/simple collation and are ordinary, nonunique indexes.

| Name / ordered key specification | Rationale | Decision | Allocated size |
| --- | --- | --- | ---: |
| `idx_movies_rating_votes_id`: `{"ratings.vote_average":-1,"ratings.vote_count":-1,"_id":1}` | Matches complete ranking order and permits vote checks in the index | Retain | 23,523,328 bytes / **22.43 MiB** |
| `idx_movies_revenue_id`: `{"financials.revenue":-1,"_id":-1}` | Positive-revenue range and complete ranking order | Retain | 16,658,432 bytes / **15.89 MiB** |
| `idx_movies_genre_date_id`: `{"genres.genre_id":1,"release_date":-1,"_id":-1}` | Genre equality followed by date range and deterministic ordering | Retain | 34,316,288 bytes / **32.73 MiB** |
| `idx_movies_title_id`: `{"title":1,"_id":1}` | Test binary ordering support without altering regex matching | **Removed** | 46,514,176 bytes / 44.36 MiB while installed |

Retained secondary overhead: **74,498,048 bytes / 71.05 MiB**, measured using
`collStats.indexSizes`. Including the unchanged **19.27 MiB** `_id_` index, total
index allocation is **90.32 MiB**. Sizes are approximate allocated storage, not RAM
usage or reserved future capacity. Inserts/deletes and indexed-field updates incur
additional maintenance; the genre index has multiple entries for multi-genre movies.
It indexes only one array path. All three queries still fetch documents for fields
outside the index; the genre projection also returns an array and uses `$elemMatch`.
[Multikey and covering-query constraints](https://www.mongodb.com/docs/manual/core/indexes/index-types/index-multikey/).

## Controlled results

Defaults were unchanged: rating >= Decimal128 `0.000`, votes >= 100; positive
revenue; Action ID 1 with `[2010-01-01, 2021-01-01)` UTC; title prefix `Star`.
Search limits were 20. Genre trends used Action, years `[2010,2021)`, limit 20.

| Workload | Before runs (ms) | After runs (ms) | Mean before → after | Reduction |
| --- | --- | --- | --- | ---: |
| Top rated | 1,070.366; 1,108.034 | 0.769; 0.720 | **1,089.200 → 0.744 ms** | 99.93% |
| Highest revenue | 668.693; 723.913 | 0.629; 0.534 | **696.303 → 0.581 ms** | 99.92% |
| Genre/date | 919.973; 884.534 | 0.867; 0.663 | **902.254 → 0.765 ms** | 99.92% |
| Title, experimental index | 798.781; 822.568 | 688.602; 651.489 | **810.675 → 670.046 ms** | **17.35%; rejected** |
| Genre trends, early filter using retained index | 2,488.180; 2,515.412 | 146.161; 115.437 | **2,501.796 → 130.799 ms** | 94.77% |

Every baseline examined **1,499,494 documents and zero index keys**. Search plans
were `COLLSCAN → SORT → PROJECTION`. Indexed search plans became
`IXSCAN → FETCH → PROJECTION → LIMIT`, with **no blocking sort**:

| Workload | After documents examined | After keys examined | Explain server time, before → after |
| --- | ---: | ---: | --- |
| Top rated | 20 | 132 | 1,107 → 0 ms |
| Highest revenue | 20 | 20 | 719 → 0 ms |
| Genre/date | 20 | 20 | 911 → 0 ms |
| Title experiment | 20 | 986,914 | 861 → 672 ms |
| Genre trends | 13,041 | 13,041 | 2,528 → 89 ms |

The explain zeros are integer-millisecond observations, **not zero execution cost**.
Rating bounds include both thresholds, but vote count follows rating in the key:
132 keys were examined to find 20 eligible movies. Genre/date is multikey only on
`genres`; its scalar date/ID ordering avoided a sort in the observed plan.

All four searches returned the same 20 rows, field values, row order and BSON
types before/after. Genre trends returned the same 11 rows with byte-identical
BSON results, including Decimal128 averages. Initial local relaxed-JSON evidence
lost small Int64 ID wrappers; the capture was corrected to canonical Extended JSON,
and the rating baseline was cross-checked against Stage 3D-A's canonical output.
Two diagnostic indexed reads were excluded from timings; no query/data repair was
needed. No workload timed out during this stage.

## Title limitation and aggregation findings

The experimental title index preserved regex `i`, escaped literals, binary title
ordering and the ID tie-break. Its bounds covered essentially the string keyspace,
not a selective `Star` range. It avoided a document scan/sort but tested **986,914
keys** to return 20 rows. The 17.35% improvement failed the predeclared threshold,
so its 44.36 MiB cost was removed. Final planner inspection restored `COLLSCAN +
SORT`. Other prefixes can behave differently; no broad prefix benchmark was run.
Regex is not collation-aware, so a case-insensitive collation index is not a fix.
No case folding, derived fields, accent-insensitive claim or search-semantic change
was introduced. [MongoDB regex index behavior](https://www.mongodb.com/docs/manual/reference/operator/query/regex/).

`genre_trends.js` now adds a document `$match` for the requested genre and an
equivalent half-open UTC date interval **before** `$unwind`. The element-level
genre match remains essential, since other genres coexist inside selected movies.
Grouping, final year filtering, projections and ordering remain unchanged. The
new plan fetches 13,041 movies, unwinds 33,953 genre entries and selects 13,041
Action associations, instead of unwinding 1,258,628 entries from the whole catalog.
Grouping and final sorting still occur over the reduced population. Six tiny
read-only fixture comparisons verified all-genres/all-years options, unknown
dates, multi-label handling and years 1, 99, 9999/exclusive 10000. With all years
and all genres selected, there is deliberately no prefilter or selective-index claim.

| Other aggregation | One bounded executionStats observation | Assessment |
| --- | --- | --- |
| Company comparisons | 1,499,494 documents scanned; 887,215 unwound links; 196,374 groups; 5,944 ms; group spilled **3 times** | Full population statistics need all accepted associations; an index cannot supply computed counts/averages or their final rank |
| Financial/year | 1,499,494 scanned; computed-year filter leaves 129,768 movies; 3 groups; 3,229 ms | Existing indexes cannot seek the computed year; a future standalone date-index/early-date-filter experiment is possible, but was not added speculatively |
| Country | 1,499,494 scanned; 828,652 links; 250 groups; 2,232 ms | Broad grouping remains; no selective predicate to justify a label index |
| Spoken language | 1,499,494 scanned; 873,795 links; 186 groups; 2,307 ms | Same limitation; original-language codes remain unrelated |

These are single instrumented observations, not repeated benchmarks. Only company
grouping spilled in this review; `allowDiskUse` remains enabled. Final planner-only
checks confirmed these four pipelines still use collection scans. No analytics-only
index, independent-array compound index or materialized collection was created.

## MySQL comparison and closeout

Both engines benefit from matching the complete ranking order and stopping after
20 qualifying movies. MySQL Stage 2C retained `(vote_average DESC, vote_count DESC,
movie_id ASC)`, removing its scan/filesort; MongoDB achieved the analogous change
on nested fields. MySQL's reported **6,324.50 → 4.78 ms** was instrumented
EXPLAIN ANALYZE timing, whereas this table reports ordinary MongoDB client fetches.
Different cache sizes, storage layouts, prior work and timing methods prevent a
cross-engine speedup claim. MongoDB's rating index uses 22.43 MiB here versus
MySQL's approximately 35.58 MiB; allocation methods also differ.

MongoDB genre filtering uses a multikey index and embedded data rather than SQL
junction/base-row lookups. Broad grouping remains expensive in both designs.
MySQL's Stage 2C company count-first rewrite was a separate algorithmic change;
MongoDB's company pipeline remains unchanged. Title matching retains the documented
MongoDB regex/binary versus MySQL `utf8mb4_unicode_ci` semantic differences.

Raw commands, hashes, output rows, explains, timings, build/drop results and metadata
are retained in ignored `data/audit/stage3dc_*.log`. The local read-only runner is
`data/audit/stage3dc_measure.py.log`; e.g. its `plan review top_rated_movies` mode
captures a planner-only review. Exact retained key definitions/names are in the
table above; no automatic deployment or benchmark runs are triggered by query files.
Stage 3 closeout adds a separate [idempotent index setup script](../mongodb/indexes/README.md)
for reproducing the retained definitions after a fresh validated import. Its two
live verification runs reused existing indexes without rebuilding them; performance
findings above remain the original Stage 3D-C measurements.

Final metadata confirms **1,499,494 movies**, unchanged document byte size and the
original `_id_` definition/allocation, plus exactly the three retained indexes.
All four search sources and four other aggregations are unchanged; only the genre
prefilter was added. No SQL, ETL, processed data or stored movie fields changed.
**Stage 3 is complete and ready for closeout within the approved scope.**
