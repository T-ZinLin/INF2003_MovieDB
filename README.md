# Movie Industry Intelligence Platform

SIT INF2003 Database Systems project. Discover movies by title or genre in MySQL
and open their MongoDB profiles using the original TMDB IDs.

```powershell
Set-Location -LiteralPath 'C:\UNI WORK\INF2003_MovieDB'
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' run_app.py
```

Open <http://127.0.0.1:5000/>. The homepage works without database credentials
and distinguishes the original 1,499,494 imported movies from the filtered
catalogue snapshot (3,940 movies). Search and profiles require at
least 1,000 votes and a known release date on or before 24 November 2026.
Top Rated requires 10,000 votes. [Policy and current evidence](docs/catalogue_policy.md).
Use **Search movies** or open <http://127.0.0.1:5000/movies> to search by a literal
title prefix, with up to 20 results. See the [search guide](docs/stage4a2_search.md)
for semantics and verified examples. Click a movie title to open its MongoDB profile
using the original TMDB ID; the **Back to** link retains your search. See the
[profile and Stage 4A completion report](docs/stage4a3_profiles.md).
Open [Genre & dates](http://127.0.0.1:5000/movies/filter) to choose a genre and
optional release dates. The start is inclusive and the end is exclusive.

**Demo movies.** Normal startup displays the catalogue with editing disabled.
For the verified persistent demo, start the existing database services, stop the
normal Flask listener if necessary and run
`& '.\.venv\Scripts\python.exe' run_app.py --demo`. Open the
[demo register](http://127.0.0.1:5000/demo-movies). The separate disposable
rehearsal uses port 5003. See the [user manual](docs/user_manual.md) for setup,
both launch modes and instructions for using the application.

[Rankings](http://127.0.0.1:5000/rankings) shows up to 20 movies as poster cards by
rating (at least 10,000 votes) or positive reported revenue. Select a card to open its
MongoDB profile and use the back link to return to the selected list.

Industry analytics use source-reported `Released` films dated from 1 January 1888
through 24 November 2026, without a base vote minimum or adult exclusion.
Only audience-rating metrics require 1,000+ votes; financial and popularity
metrics show their own contributing populations. [Analytics policy](docs/analytics_policy.md).

The [analytics landing page](http://127.0.0.1:5000/analytics/reports) links to five reports.
[Genre Trends](http://127.0.0.1:5000/analytics) shows release counts by genre and
year. [Company Analytics](http://127.0.0.1:5000/analytics/company) compares the
five company labels with the most accepted movie associations.
[Financial Analytics](http://127.0.0.1:5000/analytics/financial) charts total reported
revenue and total reported production budgets in USD by film release year.
A separate coverage table counts films with known or missing amounts.
Hover, focus or tap a rounded figure to see its exact value.
[Production Country Analytics](http://127.0.0.1:5000/analytics/country) and
[Spoken Language Analytics](http://127.0.0.1:5000/analytics/language) rank the
five stored labels with the most linked movies within the industry analytics scope.
Select a report and submit its form to run the analysis. Both year-based forms
include the start year, exclude the end year and allow up to 20 years.

Bootstrap, the styles, scripts and Chart.js are served locally, so the layout
works offline. Posters and backdrops load from the TMDB image service when
online and fall back to a local placeholder otherwise (footer: "Images: TMDB").

For a fresh installation, copy `.env.example` to the Git-ignored `.env` in the
repository root and fill in the existing `MYSQL_USER` and `MYSQL_PASSWORD` locally.
Keep both credential fields blank in the example. The launcher reads the local
file at startup, with explicit process environment variables taking precedence.
Test configurations skip the file. Restart Flask after editing local settings.
If port 5000 is occupied, the launcher exits and leaves the listener alone.
Use [connection status](http://127.0.0.1:5000/health) to check both databases.

After a reboot, use the [local recovery runbook](docs/live_integration_recovery.md#repeatable-powershell-startup)
to restart the catalogue and Demo MongoDB processes with their existing data. See
[project status](docs/project_status.md) for completed database milestones and
[ETL documentation](README_ETL.md) for the historical data pipeline. Do not rerun
ETL, imports or schema creation against the completed deployment.

Financial Analytics now leads with full reported USD totals and annual monetary
comparisons, with matched-film differences, median and mean ROI, and supporting coverage counts.
Median ROI appears first alongside the mean and their shared contributor count;
[Option C verification](docs/financial_roi_option_c.md) explains outliers and query performance.
Profiles explain the imported TMDB popularity score via an accessible info icon.
See [financial display and currency provenance](docs/financial_display.md).
