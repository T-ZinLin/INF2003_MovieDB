# Stage 2C performance evaluation

Completed 31 October 2026 (Asia/Singapore), MySQL 8.4.13. Nine estimated plans
were reviewed before five representative baseline EXPLAIN ANALYZE executions.
Original scripts, parameters, hashes, settings and raw plans are saved locally.

## Estimated plans

| Query | Selected access, estimated rows and assessment |
| --- | --- |
| Title prefix | `range` on `idx_movie_title`, 4,426 matches; index-condition filtering, no filesort. Appropriate ordered access with early LIMIT termination. |
| Genre/date | Genre `const` via unique name; junction `ref` via reverse index, 133,724 rows; Movie PK `eq_ref`; temporary/filesort. Date index considered but not chosen. Genre-first access is valid, but Movie lookups dominate. Date-first ordered access deserves a later parameter-sensitive comparison. |
| Top rated, before index | Movie `ALL`, 1,674,744 rows; rating index considered, no key selected; filesort. The broad rating predicate and mixed-column ordering explain this choice. The final authorized experiment below replaces this access path. |
| Revenue | Reverse `range` on `idx_movie_revenue`, 53,392 matches; no filesort. Appropriate existing ordered index. |
| Genre/year | Genre `const`, reverse junction `ref` (133,724), Movie PK `eq_ref`; year filter pushed down, temporary aggregation/materialization. Outer `ALL` scans grouped output. YEAR does not provide a date-index range. |
| Company, original | Covering company-name index scan (200,705 labels), reverse junction `ref`, Movie PK `eq_ref` (820,864 estimated joined rows); temporary aggregation/materialization/filesort. Fetches details before selecting five labels; optimized below. |
| Financial/year | Movie `ALL`, 1,674,744 rows; date/language-date/status-date indexes considered, none selected; YEAR filter and temporary aggregation/materialization. A date-range predicate before aggregation could reuse the date index, but must preserve every financial expression. |
| Country | Covering name scan (250 labels), reverse junction `ref`, Movie PK `eq_ref`; 641,072 joined rows estimated; temporary aggregation/materialization/filesort. Small lookup scan and sorting computed counts are reasonable; association detail reads dominate. |
| Spoken language | Covering name scan (186 labels), reverse junction `ref`, Movie PK `eq_ref`; 1,010,309 joined rows estimated; temporary aggregation/materialization/filesort. Same trade-off as country analytics. LIMIT does not bound input work. |

Estimates are not actual counts; TREE's zero-row materialization estimates did not
mean empty results. Language/date and status/date composites require their leading
columns for a normal date-range seek; they do not replace the standalone date index.

## Measurements

One baseline execution each, in the order below. Server cap: 10,000 ms; client
watchdog: 20 seconds. The service had recently started; cache state was uncontrolled.
Times include EXPLAIN instrumentation and are not repeated benchmark averages.
Parent iterator times include child work; they must not be added together.

| Query | Root time | Actual work |
| --- | ---: | --- |
| Title prefix | 3.21 ms | 20 rows returned by range scan |
| Genre/date | 3,647 ms | 52,116 Movie lookups; 13,041 matches sorted to 20 |
| Top rated | 6,799 ms | About 1.5 million Movie rows scanned; 18,191 matches sorted to 20 |
| Company, original | **Incomplete at 10-second cap** | Root 10,008 ms, zero rows, unexecuted aggregation/materialization nodes; 77,645 Movie lookups had begun |
| Financial/year | 6,330 ms | About 1.5 million rows scanned; 129,768 inputs aggregated into three years |
| Company, rewritten | 2,657 ms | Covering count phase reads 887,215 associations; detail phase performs 16,252 Movie lookups for five labels |

The initial company ANALYZE returned a partial tree with client exit zero: its
10,008 ms is **not** a completed-query time. Subsequent collection captured
SHOW WARNINGS immediately after EXECUTE. No full-company baseline retry was run.

## Implemented improvement and verification

`sql/queries/company_comparisons.sql` ranks company IDs using association counts
and the existing covering reverse index, then fetches details only for those IDs.
GROUP BY and LIMIT keep the ranking derived table from merging into the detail join.
Foreign keys make association counts equal linked-movie counts; LEFT JOIN retains
unlinked labels when the configured minimum is zero. Columns, ordering, thresholds,
decimal calculations and NULL handling are unchanged. All five views remain intact.

All five result rows, every column and their order matched the unchanged view for
the selected IDs within one read-only transaction, including a NULL rating average.
The reference plan was checked first: PRIMARY range access to five company labels.
The identical count-based ranking establishes the top five; restricting the reference
avoids repeating full-company aggregation. Cache differences preclude an exact
speedup claim, but the reduced Movie lookups demonstrate the structural improvement.

## Final authorized index experiment — retained

On 31 October 2026, the user authorized creation and evaluation of this index only:

```sql
CREATE INDEX idx_movie_rating_votes_id
    ON movie_industry_db.Movie
       (vote_average DESC, vote_count DESC, movie_id ASC)
    ALGORITHM=INPLACE LOCK=NONE;
```

**Storage checked before DDL:** data and temporary directories are on C:, with
83.89 GiB free. Movie's tablespace was 1.56 GiB. Available space exceeded the
conservative build-headroom check of twice that tablespace plus 1 GiB (4.125 GiB).
The in-place secondary-index build completed in approximately 4.01 seconds.

**Controlled comparison:** unchanged SQL and parameters (rating >= 0.000, votes
>= 100, limit 20), identical session/optimizer settings and 128 MiB buffer pool.
Each phase fetched results once as a warm-up, then ran EXPLAIN ANALYZE twice with
a 15-second SELECT limit. No hints, cache flushes or other index changes were used.

| Phase | Run 1 | Run 2 | Mean |
| --- | ---: | ---: | ---: |
| Fresh pre-index baseline | 6,388 ms | 6,261 ms | 6,324.50 ms |
| Post-index | 4.27 ms | 5.29 ms | 4.78 ms |

The observed mean fell by 99.92%, comfortably exceeding the predeclared retention
criterion of at least 20% and 50 ms improvement with identical results and automatic
index selection. These are small-sample instrumented observations; index construction
and buffer-pool state can affect timings, so this is not a general speedup guarantee.

Before: `ALL`, no selected key, `Using where; Using filesort`; about 1.5 million
Movie rows scanned and 18,191 qualifying rows sorted. After: `range` automatically
using `idx_movie_rating_votes_id`, `Using index condition`, **no filesort**. Its
estimated range was 768,644 rows, but LIMIT stopped after the iterator returned 20
matches. That output count does not reveal all index entries rejected internally
by index-condition filtering; it is not a claim that only 20 entries were examined.

Every output value and the exact order of all 20 rows matched before/after.
Rating/vote/ID ordering was checked, and metadata confirmed all pre-existing index
definitions were unchanged. The index was **retained**. The query file, views,
movie records, columns, constraints and other indexes were not modified.

The new index matches the complete ORDER BY and permits vote-count checks in the
index. Because vote_count follows vote_average, it cannot independently drive a
leading range seek; high-rated low-vote entries may still be scanned.
Title/date/popularity require base-row fetches.

Reported allocation is approximately **35.58 MiB** (2,277 InnoDB pages at 16 KiB,
from persistent index statistics). Costs include one secondary entry per movie and
maintenance on inserts, deletes and rating/vote updates. The narrower existing
rating index was retained as required; removing it would require separate workload
review and authorization. No further analytics index was added.

## Evidence and completion

Repository closeout: `sql/schema.sql` now includes the retained live index with
the same DESC/DESC/ASC definition. The schema declares 25 physical indexes;
metadata verification checks direction as well as column order. Historical
Stage 1B results retain their original 24-index count. Raw logs below are local,
Git-ignored evidence; this report contains the portable performance summary.

- `data/audit/stage2c_baseline.log`: all nine original scripts, hashes and estimated plans.
- `data/audit/stage2c_measure_20261030_161527353.log`: baseline timings and candidate plans; filename uses UTC.
- `data/audit/stage2c_company_comparison.log`: candidate SQL, actual plan, bounded reference plan, results and equality check.
- `data/audit/stage2c_auth_fix.log`: repair of the empty packaged-app login-file shadow; no passwords recorded.
- `data/audit/stage2c_index_experiment.log`: fresh plans, all four timings, source hash, exact results, storage checks, DDL and before/after index metadata.

Stage 2C, including the authorized indexing experiment, is complete; Stage 2 is
ready to close within the agreed scope. Broad analytics aggregation, random Movie
lookups, financial year filtering and parameter/cache sensitivity remain future
tuning topics. Only the authorized composite index was added. No other indexes,
columns, constraints, views or records were changed; no explicit statistics reset,
ETL/import, caching or materialized structures were introduced.
