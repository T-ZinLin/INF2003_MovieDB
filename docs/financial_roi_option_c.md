# Financial ROI — approved Option C

Implemented 26 November 2026 following explicit user approval. Financial Analytics
now shows **median ROI first and more prominently**, retains the **arithmetic mean
alongside it**, and shows their **shared contributing-film count** for each release
year. This extends the [investigation](financial_roi_investigation.md); no source
records, catalogue rules, schemas or indexes were changed.

## Interpretation and presentation

Both statistics use exactly the same films as before: source-reported Released
films within the existing date scope and selected interval, with budget > 0 and
revenue > 0. No vote minimum, small-budget exclusion or outlier trimming is added.

For each film, `ROI ratio = (revenue − production budget) / production budget`.
The median is the middle sorted ratio, or the average of the two middle ratios
for an even population. The retained mean averages individual film ratios equally;
tiny budgets can dominate it. Neither statistic is a ratio of annual totals,
net profit or investor return. Missing costs and revenue shares prevent those
interpretations. The reporting subset is small and selective; using a median
does not repair incomplete or inaccurate source figures.

| Release year | Median ROI | Mean ROI | Shared contributing films |
| --- | ---: | ---: | ---: |
| 2018 | 53.85% | 19,541.29% | 485 |
| 2019 | 33.33% | 573,290.10% | 412 |
| 2020 | 0.00% | 29,891,654.63% | 339 |

The compact ROI table precedes the matched monetary table. Median cells use the
existing raised-surface colour and slightly larger, heavier text. Both values
display two decimal places and thousands separators. The exact-value control
exposes the full returned SQL Decimal **percentage and underlying ratio** on
hover, focus or tap; Escape, a second tap or an outside interaction dismisses it.
This preserves SQL precision without conversion to JavaScript floating point.

A year with qualifying releases but no positive pairs keeps zero contributors
and **Not available** for both ROI statistics. A genuine zero ratio is **0.00%**.
An entirely empty release interval retains the existing no-results state.

The full USD summaries, annual two-series line chart, matched-film totals and
differences, coverage table, currency provenance and release-year interpretation
are retained. On narrow screens the ROI table scrolls within its focusable region,
keeping full numbers readable; contributors are in the last column. Existing
fonts, local Bootstrap, tooltips, loading indicators, animations and reduced-motion
behaviour are preserved. Other dashboards are unchanged.

## SQL design and precision

`FINANCIAL_SQL` remains one parameterised statement and one database request.
Its matching `sql/queries/financial_year_analysis.sql` was updated as well.

1. `financial_base` selects the same eligible Movie fields and positive-pair
   expressions as before, including signed Decimal subtraction before division.
2. `annual` computes every existing sum, average and coverage count unchanged.
3. `ranked_pairs` filters to the existing positive pairs, computes the same
   `DECIMAL(40,12) / paired_budget` expression as the mean, and applies
   `ROW_NUMBER()` ordered by ratio then movie ID within each release year.
   A partition count supplies the shared median population size.
4. `medians` averages positions `FLOOR((n+1)/2)` and `FLOOR((n+2)/2)`. For odd n
   they identify the same row; even n selects two. Ties have deterministic ID
   order and do not change the result. A left join retains annual coverage when
   there are no pairs, leaving median NULL.

`NO_MERGE(f)` at both base references makes MySQL materialize the filtered base
once for reuse. This is supported by the
[MySQL CTE materialization documentation](https://dev.mysql.com/doc/refman/8.4/en/derived-table-optimization.html)
and confirmed by the saved plans. Only positive-pair rows enter the window sorts.
No additional full-base scan was introduced. Ratios use the same finite Decimal
division precision as the existing mean; the UI preserves all returned digits,
not an invented infinite-precision value for recurring fractions.

## Live execution plans and timings

All checks used a read-only transaction, the unchanged **10,000 ms statement
limit**, **11-second cursor timeout**, **20-year input limit** and **20-row output
limit**. No retries, timeout increases or global/session tuning were added.

| Selected interval (end excluded) | Returned years | Query seconds |
| --- | ---: | ---: |
| 2018–2019 | 1 | 2.770 |
| 2018–2021 | 3 | 8.237; repeat 7.454 |
| 2011–2021 | 10 | 6.962 |
| 2001–2021 | 20 | 7.588 |
| 2007–2027, clamped to the existing 24 November 2026 cutoff | 20 | 7.622 |

The three-year plan uses `idx_movie_status_release`. Longer ranges choose a
single Movie table scan followed by one materialized filtered base, which is
cheaper than many wide-row lookups for those intervals. Both consumers reuse that
base. EXPLAIN reported no optimizer warnings. The existing indexes are unchanged.

A read-only diagnostic with a **stricter 1 ms hint** returned MySQL error 3024 in
0.013 s, confirming that the statement-level guard applies to the CTE query. The
production hint remains 10,000 ms. This follows MySQL's
[statement execution-time rules](https://dev.mysql.com/doc/refman/8.4/en/optimizer-hints.html#optimizer-hints-execution-time).

For comparison, the original query over the same 2007–2026 interval took 7.739 s;
every pre-existing returned field matched the new result exactly. These are local
observations, not latency guarantees. The slowest measured new query has about
1.76 s of headroom; cold caches and concurrent activity remain limitations. If a
request exceeds the guard, the existing bounded error response applies. Further
performance changes would require separate investigation, not relaxed safeguards.

## Verification

- **181 Python tests: 180 passed, one opt-in live test skipped.** New tests cover
  odd/even counts, tied/negative/zero/positive ratios, single films, zero pairs,
  entirely empty intervals, NULL versus zero, low/tiny-budget contributors,
  exact percentage formatting and accessible median-first presentation.
- Additional opt-in **real MySQL fixtures** use a read-only `JSON_TABLE` source
  with the actual production aggregation. Independent 80-digit Python Decimal
  calculations validate medians and means within 1e-16 ratio units, including
  recurring fractions, differences of a few units on trillion-dollar inputs and
  the BIGINT UNSIGNED maximum. Coverage, matched totals and differences are also
  checked. No temporary tables or writes are required.
- Live 2018–2020 medians agree with the investigation within 1e-12 percentage
  units. Every old metric matches the earlier recorded financial results exactly.
  A separate old/new query comparison confirms all old outputs across 20 years.
- **Windows Edge at 1440, 768, 390 and 320 px** verifies displayed values and
  counts, median emphasis, keyboard/hover/tap/Escape behaviour, exact tooltip
  contents, viewport fit, no document overflow and no JavaScript errors. Axe
  A/AA checks found no violations in the checked fixtures; this is not a claim
  of complete WCAG certification.
- Before/after component screenshots confirm identical summaries, chart,
  controls and coverage. Components are captured at a common origin to avoid
  subpixel text-rasterisation differences from moving coverage lower down the
  page. Actual desktop/mobile ROI screenshots are manually reviewed separately.
- Short/single-year, missing/zero/empty and large-value browser fixtures pass.
  Normal 600 ms animation is retained; reduced motion disables it. The general
  chart regression suite checks all five dashboards and their 22 fixtures.

[Stored SQL, precision and browser evidence](financial_roi_option_c_verification.json).

## Reproduce

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
& '.\.venv\Scripts\python.exe' tests/verify_financial_roi.py --output "$env:TEMP\moviedb-roi-live.json"
& '.\.venv\Scripts\python.exe' tests/render_chart_fixtures.py --output-dir "$env:TEMP\moviedb-roi-browser"
node tests/verify_financial_roi.cjs "$env:TEMP\moviedb-roi-browser"
node tests/verify_analytics_charts.cjs "$env:TEMP\moviedb-roi-browser"
```

Live checks are opt-in and require the existing local MySQL configuration.
`--fixtures-only` exercises exact MySQL arithmetic without scanning the catalogue.
The browser setup uses the existing Playwright/Edge/axe development tools;
`PLAYWRIGHT_MODULE` and `AXE_MODULE` can point to their installed locations.

## Files and preserved scope

Production changes: `app/analytics.py`, `sql/queries/financial_year_analysis.sql`,
`app/presentation.py`, `app/templates/analytics_comparisons.html`, and
`app/static/app.css`. Test additions are `test_financial_roi.py`,
`verify_financial_roi.py`, `verify_financial_roi.cjs` and the frozen pre-median
template. Existing chart fixture generation and financial verification account
for the additive median field; the chart runner clears pointer hover before
comparisons. Relevant README, policy, user manual and financial documentation
are updated.

Start/end file hashes confirm only those five production files changed during
this task. All other analytics SQL, Chart.js code, catalogue policies, MongoDB
definitions, database schema/index definitions and Demo CRUD code are unchanged.
No imported data, PowerPoint, presentation scripts, commits or pushes were changed
or created. Earlier uncommitted work remains preserved.
