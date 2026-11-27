# Financial ROI investigation

Follow-up, 26 November 2026: the user approved Option C. It is now implemented;
see [implementation and verification](financial_roi_option_c.md). The investigation
below is retained as the original evidence and pre-implementation recommendation.

26 November 2026. Investigation only: no production financial query, formula,
eligibility rule or displayed statistic was changed. Imported records remain intact.

## Finding

The arithmetic and percentage conversion are correct. The displayed statistic is
the **unweighted arithmetic mean of individual film ratios**, using only films
with strictly positive reported budget and revenue:

`film ratio = (reported revenue − reported production budget) / reported production budget`

`displayed mean percentage = AVG(film ratio) × 100`

The SQL casts before subtraction to avoid unsigned arithmetic and uses decimal
division (`DECIMAL(40,12)`), with a zero-denominator guard. The presentation filter
multiplies the ratio by 100 once, then rounds the visible percentage. Independent
60-digit Decimal calculations reproduce the existing SQL means within 1e-12
ratio units. This is not a double-percentage or integer-division bug.

This measure is a revenue–production-budget ratio, **not net profit or investor
return**. Distribution, marketing, exhibitor shares and other costs are absent.
Revenue grouped by release year is not necessarily revenue earned in that year.
Amounts below follow the dataset's USD convention; field-level currency and unit
provenance are unavailable. See [currency limitations](financial_display.md).

## Mean versus median

| Release year | Positive financial pairs | Current mean ROI | Investigated median ROI | All qualifying releases | Pair coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018 | 485 | 19,541.29% | 53.85% | 40,758 | 1.19% |
| 2019 | 412 | 573,290.10% | 33.33% | 44,802 | 0.92% |
| 2020 | 339 | 29,891,654.63% | 0.00% | 44,202 | 0.77% |

The visible whole-percentage means therefore correctly read 19,541%, 573,290%
and 29,891,655%. Median values here are investigation results, not implemented UI.
For even populations, the median averages the two middle ratios. There are 113
negative and 67 zero ratios in 2020, so its middle (170th) observation is zero.
That does not establish that the typical film industry release broke even.

Only 1,236 of 129,762 qualifying releases in these years have positive reported
pairs (0.95%). A median describes the middle of this reporting subset; it cannot
repair selective reporting, missing values or inaccurate inputs. Films with a
known zero revenue are excluded by the existing positive-pair rule, which remains
unchanged. No discovery vote threshold is applied to these financial pairs.

## Representative outliers

Stored values, not corrected estimates. IDs are MovieDB's TMDB movie IDs. ROI is
rounded to two decimals here; full Decimal results and all 1,236 contributing
records are in the [read-only evidence](financial_roi_investigation.json).

| Movie ID | Title | Year | Reported budget | Reported revenue | Calculated ROI |
| --- | --- | ---: | ---: | ---: | ---: |
| 1075391 | The Doc | 2018 | US$10 | US$543,000 | 5,429,900.00% |
| 1579451 | Black Baby | 2018 | US$2 | US$44,563 | 2,228,050.00% |
| 1684821 | corn | 2018 | US$10 | US$80,000 | 799,900.00% |
| 506972 | Khaltoor | 2018 | US$15,000 | US$100,000,000 | 666,566.67% |
| 935991 | Sedutores da Internet | 2019 | US$3 | US$7,081,810 | 236,060,233.33% |
| 1128476 | First Girlfriend | 2019 | US$2 | US$703 | 35,050.00% |
| 781040 | The Loony Park | 2019 | US$10,000 | US$1,000,000 | 9,900.00% |
| 1141706 | The Light | 2020 | US$1 | US$100,000,000 | 9,999,999,900.00% |
| 1029460 | The Western | 2020 | US$55 | US$69,000,000 | 125,454,445.45% |
| 1020261 | This Video is Nuts. | 2020 | US$1 | US$69,420 | 6,941,900.00% |

Tiny denominators demonstrably cause large ratios. For example, The Light has
a stored runtime of three minutes and zero votes; The Western has ten minutes
and one vote; Sedutores da Internet has missing runtime and zero votes. These
combinations warrant scrutiny, but short duration and low votes do not prove an
error. Entry errors, mixed units or a partial cash budget are possible explanations,
not established facts. No authoritative record-level corroboration was obtained,
so this investigation does not label records invalid or recommend deleting them.

## How strongly outliers affect the mean

These are diagnostic sensitivity calculations on the same extracted population,
**not proposed exclusions**. “Share” means share of the sum of individual ROI
ratios, not share of reported revenue or profit. Negative ratios remain included.

| Year | Largest ratio's share | Mean without largest ratio | Top five ratios' share | Mean without top five |
| --- | ---: | ---: | ---: | ---: |
| 2018 | 57.29% | 8,362.86% | 97.23% | 547.65% |
| 2019 | 99.94% | 329.17% | 99.97% | 181.37% |
| 2020 | 98.68% | 394,292.96% | 99.9973% | 822.98% |

Budgets of US$10 or less occur in 23, 28 and 63 paired films respectively. Those
films account for 89.55%, 99.96% and 98.75% of each year's ratio sum. Removing only
the largest 2020 value still leaves an extreme mean: several outliers matter.

## Options and recommendation

| Option | Usefulness and interpretation | SQL/performance and testing |
| --- | --- | --- |
| A: keep mean, explain outliers | Preserves continuity and all observations, but remains misleading if read as typical film performance. | No aggregation change; verify copy, exact-value tooltip and denominators. Lowest implementation cost. |
| B: replace mean with median | Much more resistant to tiny-budget extremes; easier to describe as the middle reported-film result. Loses the visible contrast with the existing mean. | Requires within-year ordering of positive-pair ratios; test odd/even counts, ties, empty and single pairs, precision and execution plans. |
| C: show both, median first | Recommended. Median helps interpret typical reported-film performance; mean exposes outlier sensitivity and preserves continuity. Both use exactly the same pair population. Useful for explaining SQL aggregation and data quality in INF2003. | Same median work as B, retaining the current mean. Additional labels/layout and mean/median consistency tests; no reason for separate full-base scans. |
| D: matched aggregate difference/budget | `(SUM(revenue) − SUM(budget)) / SUM(budget)` on matched positive pairs. A budget-weighted ratio answering an aggregate financial question, not the typical film question. Less dominated by tiny budgets but sensitive to large incorrect amounts and high-budget films. | Matched totals already exist, so no new SQL aggregate is intrinsically needed. Requires exact Decimal division, null/zero guard and weighted-versus-unweighted fixtures. Any UI adoption still needs approval. |

Option D produces 308.60%, 253.30% and 124.87% for 2018–2020. It is not a corrected
version of the arithmetic mean and should not silently replace it under the same
label. A trimmed mean or arbitrary budget/vote minimum would change the estimand
or population and needs separate policy justification; none is recommended here.

**Proposed decision: approve Option C**, with “Median reported-film ROI” prominent,
“Mean reported-film ROI” secondary, the shared positive-pair count visible, and a
short reporting/outlier caveat. Keep exact-value disclosure and all financial
coverage, full USD values and existing eligibility rules. This proposal has not
been implemented.

## Read-only verification and performance

- One bounded SELECT for each year; `MAX_EXECUTION_TIME(10000)` on every SELECT,
  a read-only transaction, 11-second client read timeout and `LIMIT 2001`.
  The helper fails rather than claim completeness if the cap is reached.
- Existing `idx_movie_status_release` is used. EXPLAIN shows a status/date index
  range per year, positive-pair filtering and sorting of qualifying rows; no
  full-catalogue scan. No schemas, indexes or records were changed.
- Queries returned all 485/412/339 expected pairs in **2.746 / 2.818 / 2.673 seconds**.
  Pair counts match the earlier verified production aggregate; independent
  Decimal means match its values. Median and sensitivity calculations were done
  offline. A separate primary-key lookup retrieved context for only 15 outliers.
- The earlier three-year financial aggregate took **7.861 seconds** in its saved
  verification run. The extraction timings are not timings for a proposed median
  query and do not establish performance for a 20-year window.
- If approved, MySQL 8 window functions can rank positive-pair Decimal ratios by
  year (`ROW_NUMBER`, deterministic movie-ID tie-break, and partition `COUNT`),
  then average the middle position(s). Coverage must still use the full broader
  base population; absent pairs must remain NULL. Avoid duplicate base scans.
- Before release, check bounded EXPLAIN/timings on representative permitted ranges,
  including the 20-year limit, under the existing 10-second guard. If that cannot
  fit, report the limitation instead of increasing limits. Test parity with
  independent Decimal fixtures, odd/even/tied/negative/zero/empty cases, pair
  denominators, desktop/mobile layout and exact-value accessibility.

Reproduce only when explicitly running this opt-in live investigation:

```powershell
& '.\.venv\Scripts\python.exe' tests/investigate_financial_roi.py --output "$env:TEMP\moviedb-roi-evidence.json"
```

The helper performs no writes. Its count/mean assertions deliberately fail if the
database no longer matches the saved verification snapshot, requiring review.
