# MovieDB user manual

MovieDB lets you search the TMDB catalogue, open a film’s profile, compare industry statistics and edit records in a separate demonstration workspace. This guide covers the verified Windows deployment and explains what a second machine must have to run it.

## 1. What you need

| Component | Verified environment or purpose |
| --- | --- |
| Windows PowerShell and Python | Python 3.12.10 and a local `.venv`. Microsoft Edge was used for browser verification. |
| Python dependencies | Flask 3.1.3, mysql-connector-python 9.7.0, PyMongo 4.19.0 and python-dotenv 1.2.4. Install from [requirements.txt](../requirements.txt). |
| MySQL Server 8.4.13 | Windows service `MySQL84`, port 3306. The populated `movie_industry_db` catalogue contains nine tables and five analytical views. Demo mode also needs the provisioned `movie_demo` schema and its restricted accounts and procedures. |
| MongoDB Community Server 8.0.34 | The imported `movie_industry_db.movies` collection is served on 27017. Demo mode also needs the authenticated instance on 27018 with the validated `movie_demo.demo_profiles` collection. Both listen on loopback. |
| Browser assets | Flask serves Bootstrap 5.3.8, the application styles and scripts, and Chart.js locally, so the layout works offline. Movie posters and profile backdrops load from the TMDB image service when the machine is online; offline, a dimmed film-reel placeholder and a plain profile header appear instead. The report tables remain available when charts cannot render. |

**If you received only a source archive**, first establish whether the host already has the populated stores. Python dependencies alone provide the web application; the database contents, objects and credentials are separate prerequisites. The [setup guide](../START_HERE.md) explains how to load the original and cleaned data supplied in the source submission ZIP. For a fresh target, the database operator can use the documented SQL import and Mongo loading procedures and the separate demo provisioning guide. On the completed deployment use the restart steps below. [SQL setup and import](database_import.md) · [Mongo setup](mongodb_setup.md) · [Mongo loader](mongodb_loader.md) · [Demo provisioning](stage4d4_separate_demo.md)

## 2. Configure the application

Open PowerShell in the repository root, the folder containing `run_app.py`. On the verified machine the path is:

```powershell
Set-Location -LiteralPath 'C:\UNI WORK\INF2003_MovieDB'
if (-not (Test-Path -LiteralPath '.\.venv\Scripts\python.exe')) {
    py -3.12 -m venv .venv
}
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath '.\.env')) {
    Copy-Item -LiteralPath '.\.env.example' -Destination '.\.env'
}
```

On a different host, use the actual extracted repository path. The `app` directory contains the Flask routes, templates and assets. `sql` and `mongodb` contain database definitions and query examples. `src` contains the preparation and database tooling. `docs` contains the setup guides and verification evidence.

Edit the private `.env` locally. Leave a working deployment’s settings in place. The supplied [.env.example](../.env.example) contains the variable names and non-secret defaults.

| Variables | What to supply |
| --- | --- |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE` | The local MySQL endpoint and imported `movie_industry_db` schema. The verified endpoint is `127.0.0.1:3306`. |
| `MYSQL_USER`, `MYSQL_PASSWORD` | Credentials for the authorised catalogue reader. Demo preflight expects the existing `movie_app` identity. |
| `MONGODB_URI`, `MONGODB_DATABASE` | The imported catalogue endpoint and database. The verified URI is `mongodb://127.0.0.1:27017/?directConnection=true`, with database `movie_industry_db`. |
| `DEMO_MYSQL_WRITER_PASSWORD`, `DEMO_MYSQL_SYNC_PASSWORD` | Privately supplied credentials for the dedicated local SQL writer and sync accounts. The launcher selects the `movie_demo` schema. |
| `DEMO_MONGO_PORT`, `DEMO_MONGO_SYNC_PASSWORD` | Port 27018 and the dedicated sync account’s credential. The launcher authenticates the account against `movie_demo`. |

An explicit process environment variable takes precedence over the local file. Restart Flask after changing settings. Keep `.env` outside source control, screenshots and the submission archive. Distribute the blank example and arrange credentials separately.

## 3. Start MovieDB

1. **Check MySQL.** Read its status from an ordinary PowerShell window.

   ```powershell
   Get-Service -Name MySQL84
   ```

   If the service is stopped, run this command in an elevated PowerShell window.

   ```powershell
   Start-Service -Name MySQL84
   ```

2. **Start the existing MongoDB processes.** From ordinary PowerShell, run the complete block beginning `$mongoExe =` in the [verified restart procedure](live_integration_recovery.md#repeatable-powershell-startup). It locates the existing configs and populated data, including the Windows desktop package-cache layout, recognises an already-running instance and keeps each server’s saved port and security settings. Use the whole block so `-ArgumentList` and `-WindowStyle` stay attached to `Start-Process`. Normal catalogue use needs 27017. Demo mode needs both 27017 and 27018.

3. **Choose one Flask mode.** From the repository root, run one of these commands and leave its terminal open.

   | Mode | PowerShell command |
   | --- | --- |
   | Catalogue exploration and analytics | `& '.\.venv\Scripts\python.exe' run_app.py` |
   | Catalogue plus persistent demo editing | `& '.\.venv\Scripts\python.exe' run_app.py --demo` |

4. **Check the result.** Open the homepage, then **Connection status** in the footer. Both catalogue checks should show **Connected**. In demo mode also open **Demo movies** and look for **+ Create movie**. The health page checks the two catalogue connections. The enabled register confirms that demo activation also passed. [Homepage](http://127.0.0.1:5000/) · [Connection status](http://127.0.0.1:5000/health) · [Demo register](http://127.0.0.1:5000/demo-movies)

To stop the foreground Flask server, press **Ctrl+C** in its terminal. To switch modes, stop that server and launch the other command on port 5000. The persistent databases retain their contents across Flask restarts.

## 4. Discover movies and read profiles

Catalogue search and profiles require **1,000+ rating votes** and a known release date **on or before 24 November 2026**. Top Rated uses **10,000+ votes**. The fixed cutoff supports reproducible results; there is no adult-content exclusion. The original data and separate demo records are retained. Current counts: **3,940 catalogue movies**, **271 meeting the Top Rated threshold**. [Policy and validation](catalogue_policy.md).


| Task | Steps and expected result |
| --- | --- |
| Search by title | Choose **Search movies**, enter `Inception` in **Movie title prefix** and select **Search**. While the query runs the button reads **Running…**. Search matches a literal title prefix. The filtered snapshot returns one match. Each row shows a poster thumbnail, the title, its TMDB ID, the release date (for example 15 Jul 2010), the rating out of 10 to one decimal place and the vote count. Use the date and TMDB ID to distinguish identically titled films. Up to 20 results are shown. |
| Filter by genre and date | Choose **Genre & dates**, select a **Genre** and optionally fill **Released on or after** and **Released before**. To include all of 2019, enter `2019-01-01` as the start and `2020-01-01` as the exclusive end. Select **Find movies**. The newest matching releases appear first. |
| Compare rankings | Choose **Rankings**, then **Top Rated** or **Highest Revenue**. Each list is a poster grid of up to 20 numbered cards; the top three appear as larger cards. Each card shows the rank, title, year and either the rating out of 10 with its vote count or the reported revenue. The rating list requires at least 10,000 votes. The revenue list includes positive reported revenue. Amounts use full USD display values; see **About this data** for currency-provenance limitations. |
| Read a profile | Select a title in any results list. Try Inception, TMDB 27205. The header shows the poster over the film’s backdrop, the title, tagline, year, runtime, genre chips, the rating out of 10 with a meter and the vote count. Below it, read **Overview** and **Details** (release date, runtime, status, original language and **TMDB Popularity ⓘ**), then **Production** (companies, countries and spoken languages) and **Budget & revenue**. Expand **Source metadata & provenance** for original text and parsing details. Use the profile’s **← Back to** link to restore the original search, filter or ranking. |

**Not available** indicates a stored null. **Not provided** indicates an absent field. A displayed zero is a known zero. A movie without genres shows a single **No genre recorded** chip. A company list can also be empty when the source credit could not be parsed confidently. Ratings, averages and amounts are rounded for reading; hover, focus or tap a rounded figure to see the exact stored value (for Inception, the rating shows 8.4 and the stored value is 8.364). Dates appear as, for example, 15 Jul 2010.

## 5. Run the five analytics reports

These reports use **source-reported Released films**, with known release dates from **1 January 1888 through 24 November 2026**. Release and association counts have **no vote minimum**. The date boundary defines analytical scope, not invalid source data. Audience-rating averages require a known rating and **1,000+ votes**; popularity and financial metrics retain their separate known-value denominators. There is no adult exclusion. Low-vote films can contribute to counts even though their profiles remain outside curated discovery. [Policy, verified values and performance](analytics_policy.md).

Choose **Analytics**, select a report, set its controls and select its run button. Opening a report first displays its controls. Submission runs the analytical query; the button reads **Running…** until the result loads. Year ranges use **From year (included)** and **Before year (excluded)** and span at most 20 years. Financial Analytics shows selected-period monetary totals before its annual chart; other reports start with their chart; **View the figures ↓** jumps to **Detailed figures**, whose tables give the denominators. Table values are rounded for reading (amounts to whole units, averages to two decimal places, ROI as a percentage); hover, focus or tap a rounded figure for its exact stored value. Press Escape or tap outside to dismiss the value. Open **About this data** under a result for its inclusion rules. [Report directory](http://127.0.0.1:5000/analytics/reports)

| Report | What to do and how to read it |
| --- | --- |
| Genre Trends | Choose **Action**, enter **2019** in **From year (included)** and **2020** in **Before year (excluded)**, then select **Run analysis**. The line chart shows release counts over time, with markers for each returned year. A single-year selection shows one marker. The broader release count is 1,496 for this snapshot, with 42 films contributing to the rating average. The rating average uses known ratings for films with at least 1,000 votes. |
| Production Company Analytics | Select **Compare top five companies** to see the five labels with the most accepted movie associations. Dates describe associated movie releases. BBC leads with 3,506 qualifying associations in this snapshot. |
| Financial Analytics | Enter 2018 and 2021 for three release years and select **Run financial analysis**. Start with the selected-period reported revenue and production-budget totals, then compare annual revenue/budget lines and tables. Their reporting populations differ; contributor counts appear on each summary. **Matched films: positive budget and revenue** shows median ROI first, mean ROI alongside it and their shared contributing-film count, followed by matched amounts and differences. Median is the middle sorted ROI (the average of the two middle values for an even count); the mean is highly sensitive to outliers. Neither is net profit or investor return. Hover, focus or tap either percentage for its exact value and ratio. The coverage table below counts films, not money. Revenue is grouped by release year, not the calendar year it was earned. Missing amounts remain unknown. |
| Production Country Analytics | Select **Compare top five countries** to rank the five countries with the most linked movies. Local graphical flags accompany verified country names in the horizontal bar chart and table; unsupported countries retain their name without a flag. A film can appear under more than one country. |
| Spoken Language Analytics | Select **Compare top five languages** to rank the five spoken-language labels by linked movies. The horizontal lollipop chart uses stems from zero and endpoint markers for movie association counts. These labels describe spoken languages, independently of a film’s original language. |

If a chart is missing, use **View the figures ↓** or scroll to **Detailed figures**. If the report reaches its time limit, follow the message and try later. For a year-based report, a narrower window may help. A failed request supplies no partial result.

## 6. Create, edit, synchronise and delete a demo movie

Use the persistent demo launcher on port 5000. The separate rehearsal on 5003 uses synthetic data. Its records disappear when the rehearsal ends.

1. Open **Demo movies** and select **+ Create movie**. Enter a recognisable temporary title, for example `Manual demonstration — your initials`. Only the title is required, up to 500 characters. Optional fields are release date, a positive whole budget and a vote average from 0 to 10 with up to three decimal places. Leave unknown values blank.
2. Select **Create movie**. The detail page shows the title with the full demo ID beneath it, a status badge and a three-step indicator: **Saved in MySQL → Projected to MongoDB → Acknowledged**. Compare **MySQL record** with **MongoDB demo profile**. A successful first write normally shows all three steps as **Done**, the **Synchronised** badge and **Verified profile revision 1.** in the MongoDB panel. The register lists the same record with **Revision** 1 and **Acknowledged: 1**. You can reopen the record from the register. It is separate from imported title search.
3. Select **Edit movie**, change a value and select **Save changes**. A successful edit advances the revision; the MongoDB panel then reads **Verified profile revision 2.** If another edit won first, reopen the latest record and review it before applying your intended change.
4. If you see **Pending synchronisation**, the **Projected to MongoDB** and **Acknowledged** steps show **Pending**. Read the MySQL panel first. After the dedicated Mongo service is available, select **Retry synchronisation**, which appears while a revision is pending or its profile needs verification, and check that all three steps read **Done**. Retrying can finish an outstanding acknowledgement without creating a second movie. If you see **Profile needs verification**, the revision was acknowledged but its profile could not be confirmed, and **Projected to MongoDB** shows **Needs verification**; reload the page once the Mongo service is available. If the profile is still missing or behind the saved revision, use **Retry synchronisation** to attempt recovery. A conflicting profile may require investigation; Retry does not overwrite a conflicting document at the same revision. If the application reports an uncertain SQL commit, inspect the existing ID before submitting another write.
5. To clean up your temporary movie, select **Delete movie**, tick **I confirm deletion of this movie.** and select **Delete movie**. The active record disappears but a **Deleted movie** entry with a **Deleted** badge remains. That tombstone preserves the retired ID and revision, including work still needing acknowledgement. Leave it in place.

Demo writes use separate restricted accounts and procedures. Access to the original Mongo catalogue relies on its local OS and loopback boundary. This deployment is intended for a trusted local operator. Keep the imported catalogue and its connection settings separate from the demo targets. [Storage, grants and recovery details](stage4d4_separate_demo.md)

## 7. Troubleshooting

| What you see | What to do |
| --- | --- |
| Homepage opens but search or analytics returns 503 | Check the MySQL card on **Connection status**, the `MySQL84` service, reader credentials and database name. The homepage alone does not exercise either database. Restart Flask if configuration changed. |
| A search result exists but its profile returns 503 | Check the MongoDB card on **Connection status**. Verify the imported process on 27017, the catalogue URI and database name. Use the restart block in the runbook. |
| A profile URL returns 404 for a valid TMDB ID | The imported catalogue either has no document for that ID or the film falls outside the profile rules. A profile requires at least 1,000 votes and a known release date on or before 24 November 2026. A malformed ID produces 400. |
| A Mongo config or data directory appears missing | The verified machine also stores populated data under the Windows desktop package cache. The runbook checks both locations and passes explicit data and log paths. If it still reports a missing file, locate the original populated store with the operator before proceeding. |
| **Editing unavailable** or **Awaiting database deployment approval** | Normal mode intentionally displays this screen even on a provisioned host. Stop that Flask instance and start `run_app.py --demo`. Open the register again. |
| **Demo activation refused** | Confirm both Mongo listeners and the SQL service. Check the three dedicated credentials in the private configuration. The read-only preflight in the runbook verifies schema, identity, separate Mongo processes and collection grants. Have the database operator investigate an actual mismatch. |
| **Port 5000 is already in use** | Identify the listener with the commands below. A server may already be available at the homepage. To replace a known foreground MovieDB server, stop it in its own terminal before relaunching. |
| A form shows 400, 403 or 409 | Read the field or confirmation message for 400. Reopen a fresh form after a 403 session/CSRF rejection. For a stale edit or duplicate reservation (409), inspect the saved record and its current revision before retrying. |

```powershell
Get-NetTCPConnection -State Listen -LocalPort 3306,27017,27018,5000 |
    Select-Object LocalAddress, LocalPort, OwningProcess
$flaskListener = Get-NetTCPConnection -State Listen -LocalPort 5000 -ErrorAction SilentlyContinue
if ($flaskListener) {
    Get-CimInstance Win32_Process -Filter "ProcessId=$($flaskListener.OwningProcess)" |
        Select-Object ProcessId, CommandLine
}
```

The [integration recovery runbook](live_integration_recovery.md) gives the verified start commands and log locations. The [final verification report](stage4e2_final_verification.md) records the expected application behaviour on the completed deployment.

### Financial units and popularity help

Financial amounts on imported profiles, revenue rankings and Financial Analytics
use full values such as **US$1,250,000,000**, never K/M/B abbreviations. Charts
use a USD axis title and full comma-separated ticks/tooltips. Monetary averages
round to whole units for reading; hover, focus or tap a rounded amount for its
exact decimal value. Unknown values are not converted to zero. Very large totals
that cannot be represented exactly by the chart use the exact HTML tables instead.

USD is a display interpretation of the TMDB convention, not a new conversion or
row-level currency audit. The imported file has no currency code or conversion
history. Values are not inflation-adjusted, and source outliers remain. See
[financial display and currency provenance](financial_display.md).

On a movie profile, hover over, focus or tap **ⓘ** beside **TMDB Popularity**.
The explanation describes activity such as views, votes, favourites and watchlists;
the score indicates interest, not a percentage or a rating out of 100. MovieDB
uses the imported value, not a live score. Escape, a second tap or tapping outside
dismisses the tooltip.

Chart notes: missing amounts and years absent from the returned results appear as gaps, not zeros. Financial lines use solid pink/circular markers for revenue and dashed tan/diamond markers for budgets. Full USD amounts remain in tooltips and axis labels. If all amounts are unknown or too large for exact canvas plotting, use the displayed tables. [Chart verification and limitations](analytics_charts.md).
