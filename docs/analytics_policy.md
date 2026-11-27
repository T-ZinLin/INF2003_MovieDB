# Broader industry analytics

Implemented and verified on 25 November 2026. This policy replaces the earlier
1,000-vote requirement for the five analytics dashboards. Discovery, MongoDB
profiles, both movie rankings and separate Demo CRUD retain their existing rules.
No imported data, schema, index, grants or credentials changed.

## Populations and metric rules

| Population | Definition | Verified size or example |
| --- | --- | ---: |
| Full imported catalogue | Original deduplicated source snapshot | 1,499,494 movies |
| Curated discovery | At least 1,000 votes; known release date through 24 November 2026 | 3,940 movies |
| Industry analytics | Source status `Released`; known date from 1 January 1888 through 24 November 2026 inclusive; no vote minimum | 1,119,487 movies |
| Metric-qualified films | A subset of the analytical population meeting a metric's requirements | Action/2019: 42 rating contributors among 1,496 releases |

Top Rated still requires 10,000 votes, with 271 qualifying movies. The analytical
date boundary defines scope; it does not declare earlier records invalid. Source
status is reported metadata rather than independently verified release evidence.
Unknown status/date, other statuses and dates outside the interval do not qualify.
There is no adult-flag or automatic title-based exclusion and no selectable scope.

- **Genre/year:** count qualifying releases regardless of votes. A film can belong
  to several genres, but contributes once to its selected genre/year.
- **Company:** count accepted associations before selecting the top five labels.
  Source-derived labels and the existing ETL handling of ambiguous credits remain.
  Release dates describe linked films, not company operating dates.
- **Country/language:** count each qualifying film once per linked label. Do not
  sum groups to infer unique movies or interpret spoken language as original
  language. Labels without qualifying associations are omitted.
- **Rating metrics:** use a known rating and at least 1,000 votes. Show the
  contributing-film count and preserve an unweighted mean across those films.
  A group with no eligible ratings retains its release count and a NULL average.
- **Popularity:** average known values, including genuine zero values, and show
  their contributing count. No vote minimum applies.
- **Financial:** retain the base population as the coverage denominator. Budget
  and revenue have separate known/missing populations. Positive budget/revenue
  pairs alone contribute to paired totals, differences and ROI. Decimal casts,
  unsigned subtraction protection, NULL handling and mean-of-film-ratios are
  unchanged. The approved median uses exactly the same positive pairs as the mean,
  with a shared contributor count; it adds no eligibility threshold. See
  [Option C implementation](financial_roi_option_c.md). USD is a display convention
  with documented provenance limits; difference is not audited net profit. See [financial display](financial_display.md).

Missingness and source errors can still bias these broader results. Extreme
financial values and very large ROI ratios remain as reported; this change does
not silently cap, correct or validate them. The source snapshot is not a census
of the entire film industry.

## Query implementation and performance

`app/analytics_policy.py` defines this policy separately from `app/catalogue.py`.
The five current analytical scripts under `sql/queries` match the application.
Original full-snapshot views remain unchanged and do not define current results.

Year-form parameters and validation remain unchanged. The service converts them
to direct half-open date ranges instead of filtering on `YEAR(release_date)`.
The fixed inclusive policy bounds still apply. An exclusive form year of 10000
is handled without constructing an invalid Python date. Execution remains
on demand, with a **10-second server limit and 11-second cursor timeout**.

| Report / checked input | Observed final HTTP time | Relevant plan |
| --- | ---: | --- |
| Action, 2019 only | 4.304 s | Release-date index range, genre-junction point lookups |
| Action, default 2010–2020 | 4.010 s | Same query with its wider date window |
| Financial, 2018–2020 | 8.089 s | Status/release-date index range, decimal aggregation |
| Companies | 5.547 s | Covering status/date and junction indexes rank eligible links; fetch full metrics for five selected companies |
| Countries | 7.172 s | Covering status/date and popularity scans, hash join by movie ID, junction lookups; resolve names after ranking |
| Languages | 7.166 s | Same covering/hash-join strategy on language associations |

These are single-run observations on the local host, not guaranteed latency or
a benchmark against the old curated policy. Earlier query prototypes reached
the existing timeout; their incomplete executions are not successful timings.
An unoptimised country result completed in 9.553 seconds and agreed with the
optimised count/popularity results. The first language attempt timed out; a
statement-local 16 MiB `join_buffer_size` and the verified covering hash-join
strategy allowed the final checks to finish within the unchanged deadline.
`SHOW WARNINGS` reported no rejected optimizer hints for the final plans.

The old rating-index candidate CTE and its join-order hints are not used by
industry analytics. Country/language use newly verified `USE INDEX`, `BNL` and
join-order hints, with the join buffer setting limited to those statements.
There are no server-wide setting changes. The MySQL documentation describes
[hash joins and join-buffer behaviour](https://dev.mysql.com/doc/refman/8.4/en/hash-joins.html).

Financial and association reports have limited headroom. Cold caches, concurrent
requests or larger date windows may still time out; the application will keep
its existing error handling rather than return partial results or extend limits.
No schema or architectural changes are required by the verified local workload.

## Newly verified results

| Result | Value |
| --- | ---: |
| Action releases, 2019 | 1,496 |
| Action/2019 rating contributors | 42 |
| Action/2019 average rating | 6.7589524 |
| Leading company: BBC | 3,506 associations; 2 rating contributors |
| Leading country: United States of America | 205,883 associations |
| Leading spoken language: English | 285,799 associations |

| Financial year | Releases | Known budgets | Known revenues | Positive pairs |
| --- | ---: | ---: | ---: | ---: |
| 2018 | 40,758 | 2,249 | 781 | 485 |
| 2019 | 44,802 | 2,557 | 723 | 412 |
| 2020 | 44,202 | 2,707 | 581 | 339 |

The policy-change rows, exact decimal values, original count-chart payloads and final EXPLAIN plans
are recorded in [verification evidence](analytics_policy_verification.json).
These values were observed from live queries, not hardcoded into the dashboards.
The later financial presentation replaces the coverage chart with monetary totals;
its separate evidence is linked in [financial display](financial_display.md).
Earlier Stage 2/4E and curated-policy evidence describes different populations
and workloads. Do not reuse those values as current analytics results.

## Verification and reproduction

- **172 automated tests:** 171 passed; one opt-in live sample skipped.
- Independent SQLite/Python fixtures cover source statuses, date boundaries,
  low/missing votes, known/unknown ratings and popularity, financial NULLs,
  many-to-many memberships, ranking ties and metric-specific denominators.
- Live checks cover all five reports and the default genre window; chart JSON
  matches the returned rows. A separate live discovery regression confirms the
  unchanged 3,940/271 populations, Inception result, ranking and profile access.
- All five dashboards were checked at 1440, 390 and 320 pixels: chart datasets
  match server payloads, no page overflow or JavaScript errors, and no automated
  accessibility violations at desktop/mobile widths. Existing Chart.js code,
  styles, connections, security controls and Demo CRUD code are unchanged.

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
& '.\.venv\Scripts\python.exe' tests/verify_industry_analytics.py --output-dir "$env:TEMP\moviedb-industry-verification"
& '.\.venv\Scripts\python.exe' tests/verify_catalogue_policy.py --output-dir "$env:TEMP\moviedb-discovery-regression"
```

The live verifiers require the existing local services and write only HTML/JSON
evidence files. They do not modify databases. Restart Flask to load the updated
code. Presentation files and presentation figures have deliberately not been
updated; revise those separately after reviewing these results.

## Changed files

- Application: `app/analytics_policy.py`, `app/analytics.py`, `app/__init__.py`.
- Templates: `app/templates/base.html`, `analytics.html`,
  `analytics_associations.html`, `analytics_comparisons.html`, `analytics_index.html`.
- Analytical SQL: `sql/queries/genre_trends.sql`, `financial_year_analysis.sql`,
  `company_comparisons.sql`, `production_country_analysis.sql`,
  `spoken_language_analysis.sql`.
- Tests and live verification: `tests/test_industry_analytics.py`,
  `test_app_analytics.py`, `test_app_associations.py`, `test_app_company_financial.py`,
  `test_catalogue_policy.py`, `verify_industry_analytics.py`,
  `verify_catalogue_policy.py`.
- Documentation: `README.md`, `docs/user_manual.md`, `docs/catalogue_policy.md`,
  `docs/analytics_policy.md`, `docs/analytics_policy_verification.json`.
