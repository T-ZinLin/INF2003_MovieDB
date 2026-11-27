# Production country flags

26 November 2026. Production Countries keeps its horizontal bars, ordering,
association counts and tooltips. Five local SVG flags now accompany the country
names on the chart and in its exact-data table. Spoken Languages remains the
unchanged lollipop chart; financial presentation and calculations are unchanged.

## Mapping and fallback

The explicit crosswalk in `app/country_flags.py` uses local Country primary keys:
238 → United States, 111 → Japan, 77 → France, 84 → Germany, 236 → United Kingdom.
All five were checked against both the saved lookup registry and the live Country
table. The full source name validates the key; a name alone never selects a flag.

These are the current five returned groups, not a universal country/territory
mapping. Unknown/historical keys, mismatched names and failed assets leave the
country name visible without a flag. Further mappings require a verified ID and
an appropriate asset. Flags identify source country entities, not historical flag
designs at each film's release date.

Original 4:3 SVG artwork from flag-icons is pinned and locally served (five assets,
about 2 KB total); its MIT licence and source revision are in
[`app/static/flags/README.md`](../app/static/flags/README.md). No runtime external
service, emoji rendering or additional charting dependency is used.

## Presentation and accessibility

- A small chart-local Chart.js drawing hook uses native category tick coordinates
  and reserved label padding. Flags draw before datasets/tooltips and stay aligned
  through resizing and animation. Numeric chart JSON remains unchanged; asset
  URLs are supplied separately.
- Flags render at 24 × 18 CSS pixels. Long country labels wrap on narrow screens;
  the full name remains in the tooltip and table. Existing colours, typography,
  Bootstrap, controls, hover behaviour and 600 ms chart entrance are retained.
- The table uses an empty image `alt` because the adjacent full country name is
  its text equivalent; screen readers do not hear the name twice. The existing
  focusable data table is the accessible alternative to canvas.
- Mouse/tap tooltips and keyboard “View the figures” access remain available.
  Reduced motion disables chart animation; missing SVGs preserve the text.

## Verification

- Python: **178 tests, 177 passed, one opt-in live test skipped**. Four new tests
  cover ID mappings, SVGs, unsupported/conflicting identifiers, independent flag
  metadata and the absence of flags on Spoken Languages.
- Windows Edge, **1440, 768, 390 and 320 px**, using local fixtures rendered from
  verified SQL results with external requests blocked. Five correct loaded SVGs,
  no page overflow, readable plotting area, unchanged values/sorting/table text,
  mouse/touch tooltips and keyboard table access passed.
- Automated axe WCAG A/AA checks found no violations on these country fixtures.
  This is scoped automated evidence, not a general WCAG certification.
- Before/after screenshots show only the intended flag/label-space changes in the
  country chart. Controls retain identical pixels. Financial and language charts
  retain identical pixels at all four widths and request no flag assets.
- Unsupported-ID and missing-file cases retain names and counts. Normal 600 ms
  animation and reduced-motion handling pass. No browser JavaScript errors.
- Desktop/mobile screenshots were manually reviewed for flag alignment and label
  readability. The five source assets were checked for self-contained SVG markup.

The [flag verification JSON](country_flags_verification.json) stores the browser
results. The general chart runner additionally checks all five dashboards and
edge cases; its current run is recorded in
[chart regression results](country_flags_chart_regression.json).

## Reproduce

Use the existing Python environment and the development Playwright/Edge/axe setup
described in [analytics chart checks](analytics_charts.md). These are test tools,
not production dependencies.

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
& '.\.venv\Scripts\python.exe' tests/render_chart_fixtures.py --output-dir "$env:TEMP\moviedb-flag-checks"
node tests/verify_country_flags.cjs "$env:TEMP\moviedb-flag-checks"
node tests/verify_analytics_charts.cjs "$env:TEMP\moviedb-flag-checks"
```

The flag runner writes before/after chart and table PNGs plus its JSON report.
Its frozen `tests/fixtures/analytics_counts_before_flags.js` is test-only.

## Scope and files

Production changes are limited to `app/country_flags.py`, the filter registration
in `app/presentation.py`, `app/static/flags/`, `app/static/analytics_counts.js`,
`app/static/app.css`, `app/templates/_analytics_chart.html` and
`app/templates/analytics_associations.html`. Tests and documentation accompany them.

SHA-256 comparisons against the start of this task confirm no changes to the
SQL/MongoDB definitions, application analytics/policy/routes, financial template
or Demo CRUD/synchronisation modules. Earlier uncommitted changes are preserved.
No PowerPoint or presentation-script changes, commits or pushes were made.

The separate [ROI investigation](financial_roi_investigation.md) originally
requested approval without changing statistics. The user subsequently approved
[Option C](financial_roi_option_c.md), implemented as a separate financial change.
