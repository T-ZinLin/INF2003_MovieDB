# MovieDB · Movie Industry Intelligence Platform

MovieDB lets you find a film in MySQL, open its MongoDB profile, and explore five industry dashboards built from a snapshot of **1,499,494 films**. A separate Demo workspace lets you create, edit, and delete a movie and follow its revision across both databases.

**SIT INF2003 Database Systems · Group 16**

[Start here: install MovieDB](START_HERE.md) · [User manual](docs/user_manual.md) · [Database design](docs/sql_vs_nosql_comparison.md) · [Dataset inspection](data/inspection/dataset_inspection_report.md)

![MovieDB homepage with Search movies and View analytics actions above the imported dataset counts](docs/images/moviedb-homepage.png)

## Run locally

Open PowerShell in the folder containing `run_app.py`. The verified environment uses Python 3.12, MySQL 8.4, and MongoDB 8.0. The **source submission ZIP** includes the original dataset, cleaned inputs, and a [setup guide](START_HERE.md) for populating fresh databases. For a GitHub checkout, obtain the data from the submission package.

**1. Set up Python and local configuration.**

```powershell
if (!(Test-Path .\.venv\Scripts\python.exe)) { py -3.12 -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .\.env)) { Copy-Item .\.env.example .\.env }
```

**2. Connect the databases.** Set the catalogue reader credentials and database endpoints in the private `.env` file. Process environment variables take precedence. For a fresh installation, follow the [user manual](docs/user_manual.md) and the package’s setup guide. On the existing deployment, the [recovery runbook](docs/live_integration_recovery.md#repeatable-powershell-startup) explains how to restart the populated stores after a reboot.

**3. Start the app.** Choose one mode. Both use port 5000.

| Mode | PowerShell command |
| --- | --- |
| Browse the catalogue and run analytics | `& .\.venv\Scripts\python.exe run_app.py` |
| Enable editing in the provisioned Demo workspace | `& .\.venv\Scripts\python.exe run_app.py --demo` |

Open the [homepage](http://127.0.0.1:5000/) and [connection status](http://127.0.0.1:5000/health). The homepage can render before either database is connected. On the status page, look for **Connected** on both catalogue cards. For Demo mode, also check that the [register](http://127.0.0.1:5000/demo-movies) offers **Create movie**. The [manual](docs/user_manual.md) covers Demo provisioning and the separate disposable rehearsal on port 5003.

## Explore MovieDB

| Try this | What the databases do |
| --- | --- |
| [Search for Inception](http://127.0.0.1:5000/movies?q=Inception), then open the 2010 film | MySQL returns the literal title-prefix match. Its TMDB ID, **27205**, opens one MongoDB document containing the film’s ratings, finances, and associated genres, companies, countries, and languages. |
| [Filter by genre and date](http://127.0.0.1:5000/movies/filter) or open [rankings](http://127.0.0.1:5000/rankings) | Discovery uses a fixed cutoff of 24 November 2026 and at least 1,000 votes. Top Rated requires 10,000 votes. Highest Revenue requires positive reported revenue. Search and rankings each return up to 20 films. |
| Open [Genre Trends](http://127.0.0.1:5000/analytics) and select **Action** with start year **2019** and exclusive end year **2020** | MySQL counts **1,496 releases**. Of those, **42 films** have a known rating and enough votes to contribute to the rating average. |
| Create a movie in the [Demo register](http://127.0.0.1:5000/demo-movies), edit it, then confirm deletion | MySQL commits each revision, MongoDB updates the separate Demo profile, and MySQL records the acknowledgement. A deletion tombstone preserves the retired ID. |

The [five dashboards](http://127.0.0.1:5000/analytics/reports) cover genre trends, production companies, financials, production countries, and spoken languages. They use source-reported releases from 1 January 1888 through 24 November 2026, with no minimum vote count for inclusion. Company, country, and language reports rank the five labels with the most linked films. Genre and financial reports accept up to 20 release years, with the end year excluded. [Discovery rules](docs/catalogue_policy.md) · [Analytics rules](docs/analytics_policy.md)

Financial Analytics charts total reported revenue and production budgets in USD by release year. Coverage counts show how many films reported each amount. Median and mean ROI use only films with both amounts positive. Hover, focus, or tap a rounded figure for its exact value. [Financial measures and currency](docs/financial_display.md) · [ROI calculation](docs/financial_roi_option_c.md)

Bootstrap, charts, and fonts are served locally. TMDB posters and backdrops have local fallbacks for offline use.

## Data and implementation

[Dataset inspection](data/inspection/dataset_inspection_report.md) · [ETL and data dictionary](README_ETL.md) · [Relational schema](docs/relational_schema.md) · [MongoDB document model](docs/mongodb_document_model.md) · [Demo storage and recovery](docs/stage4d4_separate_demo.md)
