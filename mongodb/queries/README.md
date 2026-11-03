# MongoDB search and filtering — Stage 3D-A

Four read-only `find()` scripts query `movie_industry_db.movies`. Edit parameters
at the start of each script; the defaults match Stage 2A. Each script can be run
independently or loaded repeatedly in mongosh without global-variable conflicts.
There are no writes, joins, aggregation pipelines or index commands.

| Script | Defaults | Ordering |
| --- | --- | --- |
| `movie_title_prefix.js` | Prefix `Star`, limit 20 | Binary title ascending, `_id` ascending |
| `movies_by_genre_date.js` | Genre ID **1 = Action**, `[2010-01-01, 2021-01-01)` UTC, limit 20 | Release date descending, `_id` descending |
| `top_rated_movies.js` | Rating >= Decimal128 `0.000`, votes >= 100, limit 20 | Rating descending, votes descending, `_id` ascending |
| `highest_revenue_movies.js` | Revenue > Int64 zero, limit 20 | Revenue descending, `_id` descending |

Limits must be 1..1,000. The default `maxTimeMs` is **10,000**, configurable from
1..60,000. Invalid parameters fail before querying. Rating thresholds are decimal
strings with at most three fractional digits, consistent with the SQL rating scale.
Dates must be real `YYYY-MM-DD` calendar dates; boundaries are midnight UTC.

From the repository root in PowerShell, use the existing local shell:

```powershell
$mongoShell = "$env:LOCALAPPDATA\Programs\INF2003-MongoDB\mongosh-2.14.1-win32-x64\bin\mongosh.exe"
$mongoUri = 'mongodb://127.0.0.1:27017/?directConnection=true&serverSelectionTimeoutMS=5000'
& $mongoShell $mongoUri --norc --quiet --file mongodb/queries/movie_title_prefix.js
& $mongoShell $mongoUri --norc --quiet --file mongodb/queries/movies_by_genre_date.js
& $mongoShell $mongoUri --norc --quiet --file mongodb/queries/top_rated_movies.js
& $mongoShell $mongoUri --norc --quiet --file mongodb/queries/highest_revenue_movies.js
```

Each script emits a result envelope with parameters, observed fetch time and rows
in **canonical Extended JSON**. `_id` remains the original BSON Int64 movie ID;
rating/popularity remain Decimal128, finances remain Int64/null, and dates remain
BSON Dates/null. Nested paths are preserved instead of flattening into SQL columns.
Only requested fields are projected. Genre filtering uses `genres.genre_id`, and
the `$elemMatch` projection returns only the matched `{genre_id, name}` in a
one-element array. These are stable project genre IDs, not external TMDB genre IDs.
See [array projection](https://www.mongodb.com/docs/manual/reference/operator/projection/elemMatch/)
and [Extended JSON output](https://www.mongodb.com/docs/mongodb-shell/reference/ejson/stringify/).

## SQL semantics and later Python use

Title input is an anchored literal prefix: regex operators and backslashes are
escaped; `%` and `_` are already literal in regex. Case-insensitive `i` matching
is practical but is **not** equivalent to MySQL `utf8mb4_unicode_ci` accent/Unicode
equivalences. Explicit `simple` collation gives binary ordering, including case
and punctuation differences, with `_id` resolving identical-title ties. Regex
matching does not adopt collation rules. Therefore limited title results can differ
even when ordinary ASCII prefix matching agrees. No claim of full matching-set or
linguistic-order equivalence is made. [MongoDB regex behavior](https://www.mongodb.com/docs/manual/reference/operator/query/regex/).

The other three queries match the Stage 2A predicates and tie-breaks. Numeric
comparisons exclude null ratings/revenues as appropriate. Known positive revenue
does not require a known budget: no budget predicate, zero substitution or computed
profit is introduced. Source outliers and unspecified financial currency remain
unchanged. The current revenue top 20 happened to contain no null budgets; the
query still projects null budgets for qualifying movies with missing budgets.

For PyMongo, reuse each script's `filter`, `projection` and ordered `sort` fields
with `find(...).collation({'locale': 'simple'}).sort([...]).limit(...).max_time_ms(...)`.
Use `Decimal128('0.000')`, `Int64(0)`, timezone-aware UTC `datetime` values and a
`MongoClient(tz_aware=True)`. Construct the title pattern with `'^' + re.escape(prefix)`
and `$options: 'i'`; do not interpolate executable code or convert decimals to floats.
`_id`, `ratings.vote_average`, `ratings.vote_count`, `financials.budget/revenue` and
`genres[0].name` map to the corresponding SQL output columns.

## Live verification — 3 November 2026

Each MongoDB script and its unchanged SQL counterpart ran **once**. MongoDB used
the 10-second server limit and a 25-second verification-process watchdog. SQL ran
inside read-only transactions with a 10-second SELECT cap after the user started
the existing MySQL84 service. No data or persistent database configuration was changed.

| Query | MongoDB rows | Observed fetch time | Comparison with SQL |
| --- | ---: | ---: | --- |
| Title prefix | 20 | 1,037 ms | Different top 20; no shared IDs in the limited results. MongoDB first title `STAR`, SQL first title `Star`; binary versus linguistic ordering is intentional |
| Genre/date | 20 | 961 ms | Every value and row order matched |
| Top rated | 20 | 1,159 ms | Every value and row order matched |
| Highest revenue | 20 | 775 ms | Every value and row order matched, including Int64 revenue `4,999,999,999` |

Filters, exact projected fields, deterministic ordering, limits, unique returned
IDs and BSON types passed checks on the captured output. Genre results contained
only Action and lay inside the half-open UTC interval. Literal regex operators,
backslash, `%`, `_` and newline inputs were checked locally without additional
database queries. No timeouts or retries occurred. Compact evidence is in
[`docs/stage3da_mongodb_query_results.json`](../../docs/stage3da_mongodb_query_results.json);
raw output is in ignored `data/audit/stage3da_*.log` files.

Only the automatic `_id` index exists. Expect collection scans and sorting work
for these filters; projecting fewer fields and returning 20 rows does not bound
the number of documents examined. These single-run fetch times include client
retrieval, have uncontrolled cache state and are **not benchmark comparisons**.
No execution-plan scan was added. Stage 3D-C should evaluate workload indexes and
case-insensitive prefix-search limitations; a collation index alone does not
accelerate regex matching. If a later run times out, record it rather than raising
limits and repeatedly retrying. [Server time-limit behavior](https://www.mongodb.com/docs/manual/reference/method/cursor.maxTimeMS/).

**Stage 3D-A is complete; Stage 3D-B can begin.** Aggregation and secondary indexing
remain separate stages.

**Stage 3D-C follow-up:** the ranking and genre/date indexes have now been retained;
these four query files and their semantics are unchanged. The title index experiment
was removed. The timings and index inventory above describe historical Stage 3D-A.
See [current performance evidence](../../docs/stage3dc_mongodb_performance.md).
