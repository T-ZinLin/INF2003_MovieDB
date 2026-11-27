# Analytics chart refinements

26 November follow-up: [local country flags](country_flags.md) now accompany
country labels. Country bars and values remain unchanged, but the flag spacing
intentionally changes their pixels. The historical results below describe the
25 November line/lollipop change; the current regression runner permits this
additional country visual change and includes an unsupported-country fixture
(22 fixtures total). Spoken Languages remains unchanged by the flag follow-up.

25 November 2026. These changes affect presentation only. SQL, optimisation,
schemas, imported records, eligibility, numerical denominators and Demo CRUD
remain unchanged. The existing local Chart.js 4.5.1 and Bootstrap assets are reused.

## Chart types and interpretation

| Report | Chart | Reading guide |
| --- | --- | --- |
| Genre | Line with circular markers | Release year versus qualifying releases, not eligible rating contributors |
| Financial | Two lines with distinct colours, dashes and markers | Solid pink circles show reported revenue; dashed tan diamonds show reported production budgets, in USD |
| Spoken language | Horizontal lollipop | A thin stem runs from zero to a circular marker at the association count; language names are on the vertical axis |
| Company / country | Existing horizontal bars | Retained without changing plotted values or layout |

The language lollipop was retained after desktop/mobile inspection: five rows
leave clear space between markers, and the endpoints make close counts easy to
compare. It uses native Chart.js points and one chart-local drawing hook for the
stems, with no extra charting dependency. Native points retain mouse/touch hit
testing and tooltips. The hook draws stems to the current animated point positions.
This follows Chart.js's [plugin interface](https://www.chartjs.org/docs/latest/developers/plugins.html).

The line charts use straight segments, no smoothing or fill. Markers remain visible
for a single-year selection. Calendar years absent from the result are inserted
as **null chart positions only**, preserving spacing and breaking the line;
no zero counts or monetary values are invented, and tables remain unchanged.
Missing financial values also break the relevant line. A tooltip for a year with
one known series identifies the missing counterpart as not reported. Real zeros
remain plotted at zero. Lines connect annual observations, not within-year estimates.

Financial summary cards, matched-film totals/differences/ROI and reporting coverage
are retained. The two reported-total series may have different contributing-film
populations. Release-year grouping does not mean revenue was earned in that year.
Differences and ROI still use positive matched financial pairs. Full USD axis
labels and tooltips have commas and no K/M/B notation; Source Serif 4 is retained.
Currency-provenance limitations remain in [financial display](financial_display.md).

## Interaction, accessibility and layout

- Report titles, axis labels, legends and data explanations identify the measures.
  Revenue and budget differ by line style and marker shape as well as colour.
- Line/lollipop tooltips use the nearest year/row, so small points need not be hit
  precisely. Mouse, tap and touch-move use Chart.js's native interaction handling.
- Existing keyboard-accessible links and labelled, focusable table regions remain
  the exact-data alternative to canvas. The canvas description includes the chart
  reading guide. Tables and value tooltips keep their existing behaviour.
- The existing 600 ms entrance animation remains, with a short 150 ms hover change.
  Both become immediate with reduced motion. Loading indicators, CSS transitions,
  local fonts, Bootstrap, cards and navigation are unchanged.
- On small screens, long language labels wrap to at most three lines, then use an
  ellipsis. Full labels remain in tooltips and tables. Year ticks can skip labels
  to avoid overlap, but every returned year retains its marker and exact tooltip.
- Monetary ticks use fewer full-size labels to preserve readable full amounts.
  If amounts are entirely unknown, or outside JavaScript's safe integer range,
  the chart falls back to the existing exact tables. Empty results draw no chart.
  The tables also remain available if Chart.js fails to load.

## Verification

Fixtures reuse the recorded verified SQL rows from
`analytics_policy_verification.json` and `financial_display_verification.json`.
The fixture renderer makes no database calls. Synthetic missing-year, missing-value,
zero, oversized-value, long-label and maximum-window cases are explicitly marked.

- The unchanged Python suite: **174 tests, 173 passed, one opt-in live test skipped**.
- Twenty-one browser fixtures cover all five reports, single/two/multiple/20-year
  windows, missing years/amounts, zero, empty results, long labels, the largest safe integer and unsafe totals.
- Chart values are compared against both source rows and rendered table cells.
  Action 2019 remains **1,496 releases**, separate from **42 rating contributors**.
- Layout/geometry checks run at **1440, 768, 390 and 320 px**, including actual
  mouse/touch tooltips, full USD ticks, exact values and keyboard table access.
- Automated WCAG A/AA checks cover the three changed reports at all four widths.
- Before/after screenshots compare the frozen original renderer with the new one
  in the same browser. Controls and table pixels must remain identical; company
  and country chart pixels must also remain identical. The three new chart types
  must differ. Desktop/mobile screenshots are manually inspected as well.
- Reduced-motion and normal-animation modes, plus a blocked Chart.js request,
  exercise the motion preferences and accessible fallback.
- A before/after hash comparison confirms no changes to SQL, MongoDB definitions
  or application Python during this chart-only task. No fresh SQL benchmark was
  needed because the queries and returned data are unchanged.

## Reproduce

Use the existing Python environment plus Playwright, Edge and axe-core. The Node
runner accepts `PLAYWRIGHT_MODULE` and `AXE_MODULE` environment variables pointing
to the installed module directories; otherwise it resolves the usual package names.
The runtime dependencies are development verification tools, not application assets.

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
& '.\.venv\Scripts\python.exe' tests/render_chart_fixtures.py --output-dir "$env:TEMP\moviedb-chart-checks"
node tests/verify_analytics_charts.cjs "$env:TEMP\moviedb-chart-checks"
```

The browser runner writes screenshots and `chart-verification.json` to the chosen
folder. Its frozen baseline in `tests/fixtures/analytics_counts_before_lines.js`
is used only for comparison and is never served by the application.

## Changed files

- `app/static/analytics_counts.js`: line/lollipop presentation and edge cases.
- `app/templates/_analytics_chart.html`: chart kind and accessible reading guide.
- `app/static/app.css`: reading-guide typography using existing tokens.
- `tests/render_chart_fixtures.py`, `tests/verify_analytics_charts.cjs`,
  `tests/fixtures/analytics_counts_before_lines.js`: reproducible regression checks.
- `docs/analytics_charts.md`, `docs/user_manual.md`, `docs/financial_display.md` and `docs/analytics_chart_verification.json`:
  reading instructions and verification notes.

The stored [verification summary](analytics_chart_verification.json) records the checked cases and visual comparisons.

PowerPoint and presentation files are unchanged. Nothing was committed or pushed.
