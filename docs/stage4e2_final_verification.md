# Stage 4E-2 final verification

**17 November 2026 · Ready for final documentation and the local presentation.** At handoff, the health page returned HTTP 200 and the application was running in demo mode. Both catalogues contained the expected 1,499,494 movies. The register contained three acknowledged deletion records and zero active demo movies.

## 1. Test Environment

| Component | Verified local target |
| --- | --- |
| MySQL 8.4.13 | Port 3306, catalogue `movie_industry_db` and separate `movie_demo` schema |
| MongoDB 8.0.34 | Catalogue `movie_industry_db.movies` on 27017. A distinct, authenticated process serves `movie_demo.demo_profiles` on 27018 |
| Flask | Windows project virtual environment, loopback port 5000. Normal startup displayed the disabled Demo page. `run_app.py --demo` passed the existing identity and privilege checks and enabled the forms |
| Browser | Microsoft Edge with Playwright and axe. Desktop 1440 px, mobile 390 px and narrow 320 px |

## 2. Automated Test Results

**160 Python tests passed, 0 failed, 0 skipped** in the final run. This includes the previous 122 application tests, one new accessible-name regression test, and 37 other project tests. The opt-in five-real-movie BSON test used a separate temporary MongoDB process and a copy of the prepared sample. Its scratch collection was cleaned up.

For ordinary regression testing from the repository root:

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
node tests/test_mongodb_indexes.js
```

Default discovery skips the opt-in test. To include it, set `INF2003_MONGODB_SAMPLE_TEST=1`, point `MONGODB_URI` at a disposable loopback MongoDB process and set `INF2003_MONGODB_SAMPLE_DIR` to a temporary copy of the prepared five-movie sample. The Node index checks and all four native harnesses also passed. The native runs are additional to the 160 tests.

## 3. Live Integration Results

| Workflow | Observed result |
| --- | --- |
| Discovery | All seven `Inception` matches agreed with saved IDs, order, dates, exact ratings and vote counts. The first 20 Action films for 2010-01-01 inclusive through 2021-01-01 exclusive matched the validated order. Both 20-row rankings matched their reference IDs. Titles, ratings, votes and revenue were checked against SQL point reads. Opening a profile and returning restored the route, parameters and ordered rows for all four lists. Empty search returned 200. Invalid search, genre, date range and ranking returned 400. |
| Profiles | TMDB 27205, 466282 and 1352799 matched MongoDB for title, date, overview, ratings, finances and all four association lists. Inception showed 8.364, 34,495 votes and 825,532,764 revenue. ID 1352799 showed rating 0.0, zero votes and unavailable date and finances. An unknown valid ID returned 404 and ID zero returned 400. The optional-field fixture verified “Not provided” for an absent field. |
| Analytics | Each initial GET showed controls without a chart. Each report was submitted once. All table cells, order and chart payloads matched the saved UI-4 reference. Chart.js labels, axes and plotted datasets matched those payloads. Action in 2019 returned 1,497 releases. BBC led companies with 3,603 associations. Financial coverage for 2018–2020 showed 2,249 / 2,558 / 2,708 known budgets and 781 / 724 / 581 known revenues. The US led countries with 220,793 and English led languages with 322,032. |
| Browser | Home, keyboard menu, discovery, profiles, reports, demo forms, detail, confirmation and error states worked. All five reports retained their exact tables with JavaScript disabled, Chart.js unavailable or chart construction failing. The fallback checks replayed the live results with the server-rendered chart fragment, avoiding further analytical queries. Final sampled pages had no horizontal page overflow, uncaught JavaScript errors or axe WCAG 2/2.1 A/AA violations. |

## 4. Database Integrity

MySQL's exact movie count and MongoDB's collection metadata count both read **1,499,494** before and after CRUD. Both stores retained the same Inception fingerprints. Its four live SQL association joins matched the embedded Mongo arrays and the saved comparison. The catalogue retained 25 SQL indexes, nine primary keys, eight foreign keys, four unique constraints and 17 checks. Mongo retained all four index definitions and the strict, error-enforcing loader validator. The full import and reconciliation evidence remains available in the [publication results](stage3cb_mongodb_import_results.json).

The two pre-existing demo states and corresponding Mongo documents were unchanged. The temporary ID was absent from both imported stores and from title search. Live SQL grants limited each demo account to its own read view/table and stored procedure. Demo activation confirmed anonymous Mongo reads were denied and the sync identity had only `find`, `insert` and `update` on `demo_profiles`.

## 5. Transaction and Synchronisation Results

| Live browser operation on temporary ID `7740687276855893436` | Independent database result |
| --- | --- |
| Create and read | SQL and Mongo acknowledged revision 1, rating 8.125 and budget 123456789. An intentional SQL update was visible inside its open transaction, invisible on a separate connection and fully rolled back. |
| Update and retry | Both stores reached revision 2. Clearing the date produced NULL and a zero rating remained 0.000. Repeating sync acknowledged the same revision. Bad CSRF returned 403, invalid input returned 400, and stale edit or duplicate reservation returned 409. Rejections preserved committed state. |
| Delete | Missing confirmation returned 400 and stale revision returned 409. The confirmed deletion removed the active row. SQL state and the Mongo tombstone both retained acknowledged revision 3, with the projected movie fields removed. |

Disposable native harnesses exercised physical Mongo outage/retry, delayed or competing acknowledgements, ownership and collision guards, foreign-key rollback, lock waits, deadlocks and a lost COMMIT reply. The lost-reply case recovered the committed result by ID without replaying the write. Reproduction entry points are `tests/verify_demo_mysql.py`, `verify_demo_sync.py`, `verify_demo_ui.py` and `verify_separate_demo.py` in the same directory. These harnesses allocate their own processes and storage.

## 6. Performance and Reliability

Planner-only EXPLAIN selected the same indexes as Stage 4E-1 for title, genre/date, rating and revenue. Seven recorded implementation hashes matched. In one warmed local browser pass, title search loaded in 101 ms, top-rated in 95 ms, highest-revenue in 80 ms and the broad Action filter in 3.42 s. These are individual page-load observations. The [technical comparison](sql_vs_nosql_comparison.md) records the historical measurement conditions.

All five live reports completed inside their configured query limits. The report SELECTs retain a 10 s server deadline and an 11 s client read timeout. Automated tests exercised invalid and idle requests, excluded end years, timeout responses and suppression of partial charts. Failure injection stayed in fixtures.

## 7. Issues and Fixes

- **Startup location.** Both Mongo processes were stopped. Normal Flask still served the homepage and disabled Demo page, while health and profiles returned 503. The populated stores were in the Windows desktop package cache and their configs named the ordinary AppData paths. Starting each existing config with its actual data and log paths restored service. The [recovery runbook](live_integration_recovery.md#repeatable-powershell-startup) now handles that layout. Rerunning its block recognised both running instances.
- **Accessible link names.** The brand and four report shortcuts had accessible names that omitted visible words. Their names now come from the visible text. The full report titles remain available as link titles. A regression test covers the shared brand and report links. The affected browser and automated checks passed after the fix.

## 8. Remaining Risks

The Mongo processes require a local restart after shutdown. Before presenting, use the runbook, check `/health` and open `/demo-movies` to confirm enabled mode. A delayed projection can remain pending until retry. Counts, fingerprints and point checks provide targeted current evidence. Full-dataset association validation was taken from prior import evidence. Browser accessibility coverage is automated and sampled.

## 9. Final Readiness Assessment

**Proceed with final documentation and presentation.** The live discovery, profile, analytics and write paths passed, the temporary active record was cleaned up, and the existing services were left running. The verification ends at Stage 4E-2.
