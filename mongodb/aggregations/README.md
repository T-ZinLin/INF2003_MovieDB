# MongoDB analytics — Stage 3D-B

Five read-only mongosh pipelines query `movie_industry_db.movies`, matching the
formulas in `sql/views/analytics_views.sql` and the defaults in `sql/queries/`.
Edit parameters at the top of each script; each runs independently or repeatedly
in a shell without global-variable conflicts. No stored analytics are created.

| Script | Defaults | Deterministic ordering |
| --- | --- | --- |
| `genre_trends.js` | Genre ID 1 (Action), years `[2010, 2021)`, limit 20 | Year ascending, genre ID ascending |
| `company_comparisons.js` | Minimum movie count 1, limit 5 | Movie count descending, company ID ascending |
| `financial_year_analysis.js` | Years `[2018, 2021)`, limit 20 | Year ascending |
| `production_country_analysis.js` | All dates, limit 5 | Movie count descending, country ID ascending |
| `spoken_language_analysis.js` | All dates, limit 5 | Movie count descending, language ID ascending |

For genre trends, `genreId = null` includes all genres. For either yearly script,
set **both** year bounds to `null` to include all years and the unknown-year group
(subject to the result limit). Years use UTC; old/future dates remain valid and
missing dates never become year zero. Rating eligibility is fixed at **100 votes**
to match the SQL views and their `_min100` output names.

From the repository root in PowerShell:

```powershell
$mongoShell = "$env:LOCALAPPDATA\Programs\INF2003-MongoDB\mongosh-2.14.1-win32-x64\bin\mongosh.exe"
$mongoUri = 'mongodb://127.0.0.1:27017/?directConnection=true&serverSelectionTimeoutMS=5000'
& $mongoShell $mongoUri --norc --quiet --file mongodb/aggregations/genre_trends.js
& $mongoShell $mongoUri --norc --quiet --file mongodb/aggregations/company_comparisons.js
& $mongoShell $mongoUri --norc --quiet --file mongodb/aggregations/financial_year_analysis.js
& $mongoShell $mongoUri --norc --quiet --file mongodb/aggregations/production_country_analysis.js
& $mongoShell $mongoUri --norc --quiet --file mongodb/aggregations/spoken_language_analysis.js
```

The result envelope contains parameters, observed fetch time and rows in canonical
Extended JSON. Field names match SQL aliases; IDs/years are Int32, counts Int64,
averages and financial totals Decimal128, and company date extrema BSON Date/null.
Parameters validate before execution: limit 1..1,000, server time 1..60,000 ms
(default **30,000**). Every pipeline enables `allowDiskUse` and binary collation.
For PyMongo, translate the same `pipeline` array and use
`collection.aggregate(pipeline, allowDiskUse=True, maxTimeMS=30000, collation={'locale': 'simple'})`;
retain `Int64`, `Decimal128` and timezone-aware dates rather than converting to floats.

## Counting and numeric semantics

- Each association pipeline unwinds **only its own array**, groups by stable ID,
  and takes the corresponding validated label name. The approved ETL/loader snapshot
  has distinct association IDs within each movie, preventing duplicate within-label
  counting. Multi-label movies contribute once to each label; group totals are not
  additive distinct-movie totals. There is no cross-product or `$lookup`.
- Companies use accepted SAFE/HEURISTIC links. AMBIGUOUS raw text/provenance is never
  parsed into links. Release-date extrema describe movies, not company lifetimes.
  Country labels describe production countries, not company headquarters; spoken
  languages never use or infer a mapping from `original_language` codes.
- Rating averages are unweighted means of non-null ratings with votes >= 100.
  Popularity averages use non-null values, including known zero. Contributing counts
  accompany averages; no eligible values means null, not zero. Decimal input keeps
  [MongoDB averages decimal](https://www.mongodb.com/docs/manual/reference/operator/aggregation/avg/).
- Financial known/missing counts and independent budget/revenue sums have separate
  populations. Paired sums, differences and ROI require **both amounts > 0**. ROI
  is the mean of each pair's `(revenue - budget) / budget`, not a ratio of totals.
  Negative differences are preserved. No currency or accounting-profit claim is made.
- Int64 financial inputs are converted to Decimal128 **before** summing, subtracting
  or dividing, avoiding Int64 overflow promotion to double. Catalog-sized integer
  totals fit exactly within Decimal128's 34 significant digits; recurring averages
  and ratios round. Counts guard every financial sum so an entirely unknown cohort
  returns SQL-like null instead of [MongoDB's default zero sum](https://www.mongodb.com/docs/manual/reference/operator/aggregation/sum/).
  Stored movie fields remain unchanged.
- SQL uses fixed decimal scales, while these pipelines retain native Decimal128
  precision. Comparisons allow absolute differences up to `1e-20` for popularity,
  `1e-7` for ratings, `1e-4` for financial averages and `1e-16` for ROI (SQL rounds
  intermediate division differently). Counts, integer totals, names, IDs, dates,
  nulls and ordering must match exactly.
- SQL LEFT JOIN views can display unused company/country/language lookup labels;
  embedded-only MongoDB cannot emit labels with no movie association. All existing
  labels are linked in this snapshot. Supporting a future standalone label catalog
  would require a separate design decision, not invented zero-count groups.

## Verification — 3 November 2026

Each pipeline ran **once** against the populated collection with a 30-second server
cap, disk spilling permitted and a 45-second process watchdog. No MongoDB timeout,
retry or error occurred. All returned fields and row orders passed comparison,
with the decimal tolerances above; projected BSON types, count invariants, filters
and limits passed checks on captured results.

| Pipeline | Rows | Observed MongoDB fetch time | SQL comparison |
| --- | ---: | ---: | --- |
| Genre trends | 11 | 2,737 ms | Live SQL matched |
| Company comparisons | 5 | 6,047 ms | Live SQL matched, including null eligible-rating average |
| Financial/year | 3 | 2,882 ms | Live SQL matched; all financial totals exact |
| Production country | 5 | 2,064 ms | Verified Stage 2B output matched |
| Spoken language | 5 | 2,140 ms | Verified Stage 2B output matched |

Unchanged SQL examples ran in read-only transactions with a 30-second SELECT cap.
Country and language hit MySQL error **3024** at that cap; they were not retried.
Their comparisons use the completed, verified `data/audit/stage2b_verify.log`
results for the same imported snapshot, not fresh SQL outputs. Three other SQL
queries completed. Small in-memory `$documents` fixtures also passed all five
pipelines, covering unknown years, all-null groups, known zero, 99/100-vote boundaries,
multi-label isolation, losses, ROI and exact amounts above JavaScript's safe integer
range. Fixtures created no collection and changed no data.

See [compact evidence](../../docs/stage3db_mongodb_aggregation_results.json);
raw captures are in ignored `data/audit/stage3db_*.log`. Only the automatic `_id`
index exists. Full input scans and grouping remain substantial work even with
small output limits; company grouping has many distinct IDs. Disk spill is permitted,
not claimed to have occurred. These single runs have uncontrolled cache state and
are **not benchmarks or cross-engine speedup measurements**. No explain/benchmark
reruns were added. Record future timeouts rather than repeatedly raising limits.
[Aggregation resource options](https://www.mongodb.com/docs/manual/reference/method/db.collection.aggregate/).

**Stage 3D-B is complete. Stage 3D-C can evaluate indexes and optimisation when
authorised; none were implemented here.**

**Stage 3D-C follow-up:** genre trends now applies an equivalent document filter
before `$unwind`, retaining its element filter and all output semantics. It reuses
the retained genre/date index; all-years/all-genres options remain supported.
The measurements above are historical Stage 3D-B observations. See the
[Stage 3D-C report](../../docs/stage3dc_mongodb_performance.md) for current index
definitions, controlled evidence and remaining full-scan analytics.
