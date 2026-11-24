# MovieDB user manual

MovieDB lets you search the TMDB catalogue, open a film’s profile, compare industry statistics and edit records in a separate demonstration workspace. This guide covers the verified Windows deployment and explains what a second machine must have to run it.

## 1. What you need

| Component | Verified environment or purpose |
| --- | --- |
| Windows PowerShell and Python | Python 3.12.10 and a local `.venv`. Microsoft Edge was used for browser verification. |
| Python dependencies | Flask 3.1.3, mysql-connector-python 9.7.0, PyMongo 4.19.0 and python-dotenv 1.2.4. Install from [requirements.txt](../requirements.txt). |
| MySQL Server 8.4.13 | Windows service `MySQL84`, port 3306. The populated `movie_industry_db` catalogue contains nine tables and five analytical views. Demo mode also needs the provisioned `movie_demo` schema and its restricted accounts and procedures. |
| MongoDB Community Server 8.0.34 | The imported `movie_industry_db.movies` collection is served on 27017. Demo mode also needs the authenticated instance on 27018 with the validated `movie_demo.demo_profiles` collection. Both listen on loopback. |
| Browser assets | Flask serves the application styles, navigation and Chart.js locally. The page also references a Bootstrap stylesheet on jsDelivr. The exact report tables are available when charts cannot render. |

**If you received only a source archive**, first establish whether the host already has the populated stores. Python dependencies alone provide the web application; the database contents, objects and credentials are separate prerequisites. Obtain the course project data or authorised database handoff from the team. For a fresh target, the database operator can use the documented SQL import and Mongo loading procedures and the separate demo provisioning guide. On the completed deployment use the restart steps below. [SQL setup and import](database_import.md) · [Mongo setup](mongodb_setup.md) · [Mongo loader](mongodb_loader.md) · [Demo provisioning](stage4d4_separate_demo.md)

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

4. **Check the result.** Open the homepage, then **Connection status**. Both catalogue checks should succeed. In demo mode also open **Demo movies** and look for **Create movie**. The health page checks the two catalogue connections. The enabled register confirms that demo activation also passed. [Homepage](http://127.0.0.1:5000/) · [Connection status](http://127.0.0.1:5000/health) · [Demo register](http://127.0.0.1:5000/demo-movies)

To stop the foreground Flask server, press **Ctrl+C** in its terminal. To switch modes, stop that server and launch the other command on port 5000. The persistent databases retain their contents across Flask restarts.

## 4. Discover movies and read profiles

| Task | Steps and expected result |
| --- | --- |
| Search by title | Choose **Search movies**, enter `Inception` and submit. Search matches a literal title prefix. The verified snapshot returns seven matches. Use the date and TMDB ID to distinguish identically titled films. Up to 20 results are shown. |
| Filter by genre and date | Choose **Genre & dates**, select a genre and optionally enter either or both release dates. To include all of 2019, enter `2019-01-01` as the start and `2020-01-01` as the exclusive end. Submit the form. The newest matching releases appear first. |
| Compare rankings | Choose **Rankings**, then **Top Rated** or **Highest Revenue**. The rating list requires at least 100 votes. The revenue list includes positive reported revenue. Each list has up to 20 entries. The source does not establish a common currency. |
| Read a profile | Select a title in any results list. Try Inception, TMDB 27205. Read its overview, ratings, financial details, genres, companies, countries and languages. Expand **Source metadata & provenance** for original text and parsing details. Use the profile’s **Back to** link to restore the original search, filter or ranking. |

**Not available** indicates a stored null. **Not provided** indicates an absent field. A displayed zero is a known zero. A company list can also be empty when the source credit could not be parsed confidently.

## 5. Run the five analytics reports

Choose **Analytics**, select a report, set its controls and submit the displayed form. Opening a report first displays its controls. Submission runs the analytical query. Year ranges include the start, exclude the end and span at most 20 years. Read the detailed tables for precise figures and denominators. [Report directory](http://127.0.0.1:5000/analytics/reports)

| Report | What to do and how to read it |
| --- | --- |
| Genre Trends | Choose Action, start 2019, end 2020 and run. The release count is 1,497 for this snapshot. The rating average uses known ratings for films with at least 100 votes. |
| Production Company Analytics | Run the comparison to see the five labels with the most accepted movie associations. Dates describe associated movie releases. BBC has 3,603 links in this snapshot. |
| Financial Analytics | Start with 2018 and end with 2021 for three release years. Compare budget and revenue coverage first. The paired measures use films with both positive amounts. A blank or unknown figure should not be counted as zero. |
| Production Country Analytics | Run the report to rank the five countries with the most linked movies. A film can appear under more than one country. |
| Spoken Language Analytics | Run the report to rank the five spoken-language labels by linked movies. These labels describe spoken languages, independently of the original-language code. |

If a plot is missing, scroll to the detailed table. If the report reaches its time limit, follow the message and try later. For a year-based report, a narrower window may help. A failed request supplies no partial result.

## 6. Create, edit, synchronise and delete a demo movie

Use the persistent demo launcher on port 5000. The separate rehearsal on 5003 uses synthetic data. Its records disappear when the rehearsal ends.

1. Open **Demo movies** and select **+ Create movie**. Enter a recognisable temporary title, for example `Manual demonstration — your initials`. Only the title is required, up to 500 characters. Optional fields are release date, a positive whole budget and a vote average from 0 to 10 with up to three decimal places. Leave unknown values blank.
2. Select **Create movie**. On the detail page, note the demo ID, **Current revision** and **Last acknowledged**. Compare **MySQL record** with **MongoDB demo profile**. A successful first write normally shows revision 1 in both. You can reopen the record from the register. It is separate from imported title search.
3. Select **Edit movie**, change a value and select **Save changes**. A successful edit advances the revision. If another edit won first, reopen the latest record and review it before applying your intended change.
4. If you see **Pending synchronisation** or **Profile needs verification**, read the MySQL panel first. After the dedicated Mongo service is available, select **Retry synchronisation** and compare the revisions again. Retrying can finish an outstanding acknowledgement without creating a second movie. If the application reports an uncertain SQL commit, inspect the existing ID before submitting another write.
5. To clean up your temporary movie, select **Delete movie**, tick the confirmation box and submit. The active record disappears but a **Deleted** entry remains. That tombstone preserves the retired ID and revision, including work still needing acknowledgement. Leave it in place.

Demo writes use separate restricted accounts and procedures. Access to the original Mongo catalogue relies on its local OS and loopback boundary. This deployment is intended for a trusted local operator. Keep the imported catalogue and its connection settings separate from the demo targets. [Storage, grants and recovery details](stage4d4_separate_demo.md)

## 7. Troubleshooting

| What you see | What to do |
| --- | --- |
| Homepage opens but search or analytics returns 503 | Check the MySQL line on **Connection status**, the `MySQL84` service, reader credentials and database name. The homepage alone does not exercise either database. Restart Flask if configuration changed. |
| A search result exists but its profile returns 503 | Check the Mongo line on **Connection status**. Verify the imported process on 27017, the catalogue URI and database name. Use the restart block in the runbook. A 404 for a valid ID means no document was found. A malformed ID produces 400. |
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
