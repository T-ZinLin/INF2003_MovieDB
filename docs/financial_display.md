# Financial presentation and TMDB popularity

Updated 26 November 2026. This is a financial refinement of the broader
[analytics policy](analytics_policy.md), not a new population or import.

## Financial reading order

1. Selected-period total reported revenue and production budgets, each with its
   own contributing-film count and the full qualifying-film denominator.
2. Annual reported revenue/budget lines and the existing monetary tables. See [chart refinements](analytics_charts.md).
3. Matched-film median and unweighted mean ROI, followed by matched totals and
   differences. Median is displayed first with greater emphasis; both statistics
   share one contributing-film count. Only films with
   both budget and revenue strictly positive contribute to these measures.
4. The retained reporting-coverage table, explicitly counting movies rather
   than money. Each known/missing pair sums to the year's qualifying films.

Reported totals are incomplete source sums, not complete industry totals. The
two headline amounts use different populations and must not be subtracted to
infer performance. Use matched-film differences instead. Revenue minus production
budget is not net profit: marketing, distribution, revenue shares and other costs
are not accounted for. Annual grouping uses the film's release year; revenue may
have been earned over several calendar years. Source outliers are retained.

The original totals/display refinement required no SQL changes. The subsequently
approved [Option C median implementation](financial_roi_option_c.md) extends the
same financial statement while preserving its existing outputs and population.
`financial_summary` adds the disjoint annual sums with Decimal arithmetic
and separately adds contributor counts. An entirely unknown amount stays NULL;
zero is preserved when present. It does not average yearly averages or ROI ratios.
All existing date/status/vote rules and 10-second SQL/11-second cursor limits remain.

ROI for each positive pair is `(revenue − production budget) / production budget`.
The median is the middle sorted ratio, averaging the two middle ratios when the
count is even. The mean weights every film equally and is highly sensitive to
outliers, especially tiny budgets. Neither is net profit, an investor return or
a ratio of annual totals. Both describe the reporting subset, not all releases;
median robustness does not correct missing, selectively reported or inaccurate
source data. No small-budget or low-vote records are excluded.

Both percentages display two decimal places with thousands separators. Hover,
keyboard focus or tap exposes the exact SQL Decimal as a percentage and its
underlying ratio. Escape, a second tap or an outside interaction dismisses the
tooltip. A year with no positive pairs shows **Not available** for both statistics,
with zero contributors; a genuine zero ROI displays **0.00%**.

## Full USD display and currency provenance

Imported movie profiles, Highest Revenue cards and financial tables/summaries use
full amounts such as `US$1,250,000,000`. Monetary averages/differences round only
for display, with the exact decimal accessible through the existing value tooltip.
The separate Demo CRUD formatter and editable values are unchanged.

The chart retains exact decimal strings in its payload and uses full USD tooltip
amounts and full comma-separated axis ticks. Null points remain null. Canvas
receives only safe integer amounts; if any amount cannot be represented exactly,
the chart remains hidden and the existing exact-table fallback stays visible.
No monetary value is abbreviated to K, M or B, nor silently rounded through a
JavaScript Number conversion. The responsive tables scroll within their region.

**Verification limit:** USD is a display interpretation consistent with commonly
documented TMDB usage, not a verified currency attribute on each imported record.
The [actual dataset publisher](https://www.kaggle.com/datasets/asaniczka/tmdb-movies-dataset-2023-930k-movies)
identifies TMDB as its source, but its retrieved description does not explicitly
specify the budget/revenue currency. The local 24-column snapshot has no currency
code, exchange-rate history or inflation basis; its existing ETL does no currency
conversion. Other TMDB collectors explicitly describe the API's budget/revenue
as USD, for example this [collector's dataset dictionary](https://huggingface.co/datasets/ashen97/TMDB-box-office),
which corroborates the convention but is **not** evidence auditing this snapshot.
The upstream TMDB Primary Facts currency guidance could not be retrieved during
this check (access denied). Therefore primary-source verification of the currency
convention is incomplete, and the UI explicitly flags that currency consistency
is not independently verified. No exchange-rate or inflation adjustment is applied.
Historical statements that the imported file itself does not establish currency
remain valid; the new USD label does not change stored numeric values.

## TMDB Popularity information

The profile label is **TMDB Popularity ⓘ**. Its button reuses the exact-value
tooltip's styling and interaction handler: mouse hover and keyboard focus reveal
it; tap/click pins it; Escape, another tap or an outside interaction dismisses it.
The button has an accessible name and is linked to the visible `role="tooltip"`
with `aria-describedby`. A native title provides a no-JavaScript fallback.

The explanation refers to views, votes, favourites and watchlists, consistent with
[TMDB's popularity documentation](https://developer.themoviedb.org/docs/popularity-and-trending).
Higher scores indicate interest, not percentages or ratings out of 100. MovieDB
shows its imported snapshot value, not live TMDB activity. Analytics labels now
say Average TMDB popularity and their scope explanations clarify the same limits.

## Verification

The following records the earlier totals/display check. Current median query
plans, short/long-range timings, precision fixtures and browser results are in
[Option C verification](financial_roi_option_c.md).

The bounded live Financial Analytics request for 2018–2020 completed in **7.861 s**.
Every annual amount, denominator, positive-pair metric and ROI matched the previous
broader-policy evidence exactly. No query plan change was introduced. This is a
single local observation, not a latency guarantee; existing timeout headroom and
cold-cache/concurrency limitations still apply.

| Selected-period result | Verified value |
| --- | ---: |
| Qualifying films | 129,762 |
| Total reported revenue | US$79,415,450,163 |
| Revenue contributors | 2,085 |
| Total reported production budgets | US$25,855,561,285 |
| Budget contributors | 7,513 |

Independent film fixtures verify summary sums/counts across years, NULL versus
zero, low/unknown votes, and values beyond JavaScript and default Decimal precision.
The full automated suite has 174 tests: 173 passed, one opt-in live test skipped.
Live Inception and Highest Revenue pages also returned 200. Browser checks cover
1440, 390 and 320 px, chart payloads/ticks/tooltips, missing/zero/unsafe-large values,
hover/focus/touch/Escape/outside dismissal, and automated WCAG A/AA checks.
There was no document overflow or browser JavaScript error.
[Stored live results and verification summary](financial_display_verification.json).

Reproduce the read-only live check (local services required):

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
& '.\.venv\Scripts\python.exe' tests/verify_financial_display.py --output-dir "$env:TEMP\moviedb-financial-verification"
```

No imported data, schemas, indexes, eligibility policies, Demo CRUD logic or
PowerPoint files changed. No commit or push was performed.

## Files changed by this refinement

- Formatting and response presentation: `app/presentation.py`, `app/routes.py`.
- Templates: `movie_profile.html`, `rankings.html`, `analytics_comparisons.html`,
  `analytics.html`, `analytics_associations.html` under `app/templates/`.
- Shared presentation assets: `app/static/analytics_counts.js`, `exact_values.js`,
  `app.css`.
- Tests: `tests/test_industry_analytics.py`, `test_app_company_financial.py`,
  `test_app_profiles.py`, `test_app_rankings.py`, `verify_industry_analytics.py`,
  and new `verify_financial_display.py`.
- Documentation: `README.md`, `docs/user_manual.md`, `docs/analytics_policy.md`,
  this document and `docs/financial_display_verification.json`.

The workspace also retains the earlier uncommitted broader-analytics changes.
Their SQL files were not changed further by this financial-display refinement.
