# UI-4 — analytics dashboard redesign

Completed 13 November 2026, following visual approval of UI-2 and UI-3. Ready
for visual review. UI-5 and Stage 4E have not been started.

## Presentation changes

- **Analytics directory:** a numbered editorial index introduces the five
  research perspectives, with concise descriptions and full-row report links.
- **Genre/year:** grouped genre and year controls, explicit inclusive/exclusive
  boundaries, a release-count chart and an exact yearly-results table.
- **Companies:** fixed report scope is visible before execution. The horizontal
  association chart connects to separate release-date and audience-data tables.
- **Financial/year:** consistent year controls, distinct burgundy and tan
  coverage series, and clearly separated coverage, reported-amount and
  positive-pair tables. Currency and ROI explanations remain intact.
- **Countries:** horizontal association comparison, readable scope notes and a
  complete table of identities, counts, date coverage and popularity.
- **Languages:** the same report structure, retaining the distinction between
  linked spoken languages and original-language codes.

All reports share editorial headings, compact navigation, parameter panels,
chart/table links and clear initial, empty and error states. Tables preserve
every column and exact value, with right-aligned numerical fields and focusable
horizontal scroll regions. Wide-table explanations sit outside the scroll area.

Chart changes are presentation-only: coordinated colors, quieter gridlines,
readable ticks and legends, bounded bar widths, responsive height and wrapped
tooltip titles. Long axis labels may be shortened, while tooltips and tables
retain full names. Counts, series mappings, bar orientation and zero baselines
remain unchanged. Native form submission remains on-demand; no synthetic
progress indicator, background refresh or additional summary query was added.

## Files changed in UI-4

| File | Purpose |
| --- | --- |
| `app/templates/analytics_index.html` | Editorial report directory |
| `app/templates/analytics.html` | Genre/year report |
| `app/templates/analytics_comparisons.html` | Company and financial reports |
| `app/templates/analytics_associations.html` | Country and language reports |
| `app/templates/_analytics_nav.html` | Shared report navigation |
| `app/templates/_analytics_chart.html` | Chart container and exact-figures link |
| `app/templates/_analytics_ui.html` | New reusable headings, states and detail-section macro |
| `app/static/app.css` | Analytics styling and responsive rules |
| `app/static/analytics_counts.js` | Chart presentation and resilient table fallback |
| `docs/project_status.md` | Approval and UI-4 review status |
| `docs/ui4_review.md` | This handoff |

Earlier UI-2/UI-3 changes remain uncommitted. UI-4 changed no Python backend,
routes, queries, views, parameters, thresholds, ordering, connection settings,
deadlines, credentials, data, CRUD or synchronisation code. No framework or
frontend dependency was added. No ETL, import, commit or push was performed.

## Verification

- **122 existing application tests passed**, including SQL/view contracts,
  on-demand execution, validation, query limits/deadlines, timeout/error behavior,
  exact precision, NULL/zero distinctions and safe chart mappings.
- JavaScript syntax and `git diff --check` passed.
- All five live MySQL reports succeeded before implementation. Their responses
  and rendered contexts were saved locally for an exact comparison, avoiding
  repeated queries during layout testing.
- All five final browser form submissions succeeded. Every table header/cell,
  row order and serialized chart value matched the saved pre-redesign output:
  Action for 2019 (end 2020), financial years 2018–2020 (end 2021), and the
  existing fixed top-five company/country/language reports.
- Initial GET pages had no chart or report results. Existing automated tests
  verify that they do not execute report queries; the genre form still loads
  only its existing genre lookup.
- **32 report states** covered populated results, initial forms, empty results,
  timeouts, service errors, invalid year ranges, long unbroken names, large
  financial values, precise decimals, NULLs, zero counts and 20-year windows.
  Fixture cases remained isolated from the live databases.
- Every state fit **1440, 1024, 768, 390 and 320px** without whole-page horizontal
  overflow. Wide tables remained scrollable with the keyboard. The final
  horizontal-axis adjustment was rechecked on all three association reports
  and their long-label cases.
- axe WCAG A/AA checks at desktop/mobile widths found no violations in the
  32 states. The landing page also passed at desktop, tablet and mobile widths.
  No browser JavaScript errors were observed. These are targeted checks rather
  than a full accessibility certification.
- Chart bar contrast against the chart surface is approximately **3.81:1** for
  burgundy and **7.64:1** for tan. Primary/muted text contrast is approximately
  **14.37:1 / 6.85:1** against the same surface.
- All five reports retained identical readable tables and their explanatory
  fallback with Chart.js blocked, its constructor forced to fail, and JavaScript
  disabled. Normal chart labels, counts, orientation, legend and tooltip values
  were inspected. No underlying analytical precision was reduced.
- Desktop/mobile screenshots of the homepage, search, filtering, revenue
  rankings and Inception profile were byte-identical with the pre-UI-4 CSS.
  UI-2/UI-3 layouts and navigation remain unchanged.

## Limitations

No live analytics integration blocker or unresolved layout issue remained in
the reviewed cases. Long categorical axis labels are deliberately shortened on
narrow screens; full names remain in tooltips and the detailed tables. Wide
tables scroll instead of hiding or rounding data. Bootstrap retains its existing
CDN dependency.

The earlier MongoDB outage was resolved in the separate user-requested restart
before UI-4. UI-4 itself made no database infrastructure changes. CRUD activation
and redesign remain outside this stage.

## Launch and visual review

The review instance uses <http://127.0.0.1:5002/analytics/reports> while running.
It uses the same application factory and local configuration; the port choice
does not change repository settings or replace an existing Flask instance.

For normal startup, stop your existing Flask instance first and run from the
repository root:

```powershell
& '.\.venv\Scripts\python.exe' run_app.py
```

Open <http://127.0.0.1:5000/analytics/reports>. Restart Flask after template
changes, then hard-refresh the browser for CSS/JavaScript updates. Visit each
report and submit its existing form to display results:

- `/analytics` — choose a genre and inclusive-start/exclusive-end year range.
- `/analytics/company` — compare the top five companies.
- `/analytics/financial` — select a year range.
- `/analytics/country` — compare the top five production countries.
- `/analytics/language` — compare the top five spoken languages.

Review narrow-screen charts and scroll the detailed tables to inspect all
columns. Stop at UI-4 pending visual approval; do not proceed to UI-5 or Stage 4E.
