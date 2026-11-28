# Stage 4D-4 · Separate demo storage

> The approved persistent local stores were recovered and live-verified on 13 November 2026. For ordinary restart, use the [integration recovery runbook](live_integration_recovery.md). The first-time provisioning and disposable rehearsal below are historical setup procedures, not required to restart the existing deployment.

The approved persistent local deployment passed the [17 November integration checks](stage4e2_final_verification.md). Start it with `run_app.py --demo` on port 5000. Normal startup serves the catalogue with demo writes disabled. For a separate disposable rehearsal, use the following command from the project root.

```powershell
& '.\.venv\Scripts\python.exe' tests\verify_separate_demo.py --serve
```

Open <http://127.0.0.1:5003/demo-movies>. The rehearsal uses temporary native databases, a small synthetic catalogue, generated credentials and the same activation checks as the final launcher. Search for “Imported” to open its ordinary profile. Create a titled demo movie to see its SQL and acknowledged Mongo details. Ctrl+C closes the rehearsal and discards its data. For nonstandard installations supply `--mysqld PATH --mongod PATH`.

## Storage and permissions

| Purpose | Target | Access from Flask |
| --- | --- | --- |
| Discovery, rankings, five analytics reports | Original MySQL `movie_industry_db` | Existing `movie_app` SELECT connection |
| Demo record and durable revision registry | MySQL `movie_demo.Movie` and `movie_demo.Demo_Movie_State` on the same server | Fresh writer connection with SELECT on `Demo_Movie` and EXECUTE on `demo_movie_write` |
| Synchronisation state and acknowledgement | Same demo schema | Separate SQL sync connection with SELECT on `Demo_Sync_State` and EXECUTE on `demo_sync_ack` |
| Imported profiles and ID collision lookup | Existing catalogue Mongo instance, `movie_industry_db.movies` | Existing catalogue client, queried with `find_one` |
| Demo profiles and deletion tombstones | Separate, authenticated loopback Mongo instance, `movie_demo.demo_profiles` | `movie_demo_sync`, authenticated in `movie_demo`, with only find/insert/update on that collection |

The new schema retains the marker, permanent registry, optimistic revision and fixed definer procedures. CREATE checks the candidate against the imported SQL primary key inside the procedure, including direct calls. The HTTP create form additionally checks the imported Mongo collection before SQL commit. The reconciler checks it again before projection. An unavailable check fails closed. Keep imports frozen during the demo. A future import must coordinate ID reservation against the permanent registry, including retired IDs.

A second Mongo process gives the demo its own enforced credentials while the original server continues its established catalogue service. A second database on the original unauthenticated process would share its access policy. The restricted sync identity belongs solely to the new process. The original server's existing OS/loopback trust boundary still applies to other local software.

## One-time setup after approval

1. **MySQL.** Confirm backups/restore evidence, the target server and the scope of the new schema and accounts. Have the DBA create an empty `movie_demo` schema (utf8mb4 / utf8mb4_unicode_ci), a locked `movie_demo_definer@localhost`, and restricted local logins `movie_demo_writer@localhost` and `movie_demo_sync@localhost` with separate privately supplied passwords. Use strict SQL mode. Apply only the Stage 4D-4 proposal with the MySQL client configured to stop on errors. The script defines two tables, two views, two routines and all required object grants. The only imported object permission it grants is SELECT on the `movie_id` column to the locked definer. Verify all three effective grants and the existing reader's SELECT grant. Verify the service accounts' TCP `CURRENT_USER()` matches the pinned identities before activation. [Exact SQL and grant statements](../sql/proposals/stage4d4_separate_demo.sql)
2. **Dedicated Mongo process.** In a trusted local session select a free loopback port (default 27018) and a new private directory owned by the operator. For the first run from PowerShell:

   ```powershell
   $demoDir = Join-Path $env:LOCALAPPDATA 'INF2003-demo-mongo-data'
   if (Test-Path -LiteralPath $demoDir) { throw 'First setup requires a new directory.' }
   if (Get-NetTCPConnection -State Listen -LocalPort 27018 -ErrorAction SilentlyContinue) { throw 'Choose a free demo port.' }
   New-Item -ItemType Directory -Path $demoDir | Out-Null
   $bin = Join-Path $env:LOCALAPPDATA 'Programs\INF2003-MongoDB\mongodb-win32-x86_64-windows-8.0.34\bin\mongod.exe'
   & $bin --auth --bind_ip 127.0.0.1 --port 27018 --dbpath $demoDir
   ```

   Keep that window running. From another window verify the listener PID and its executable/command line match this exact port, directory and `--auth`. From the repository root set `$shell` to the mongosh path shown below and run `& $shell --host 127.0.0.1 --port 27018`. On the fresh instance use the localhost exception once to create the first administrator in `admin`. Use `passwordPrompt()` locally and retain that credential outside Flask. Reconnect as that administrator before provisioning the collection and sync user.

   ```javascript
   // First local connection to the verified fresh process
   db.getSiblingDB("admin").createUser({user:"demo_admin", pwd:passwordPrompt(),
                                       roles:[{role:"root", db:"admin"}]})
   ```

   ```powershell
   $shell = Join-Path $env:LOCALAPPDATA 'Programs\INF2003-MongoDB\mongosh-2.14.1-win32-x64\bin\mongosh.exe'
   & $shell --host 127.0.0.1 --port 27018 --username demo_admin --authenticationDatabase admin --password
   ```

   ```javascript
   const opts = db.adminCommand({getCmdLineOpts:1}).parsed;
   printjson({port:opts.net.port, directory:opts.storage.dbPath, authorization:opts.security.authorization});
   // Confirm the dedicated port, directory and "enabled" before continuing.
   const demo = db.getSiblingDB("movie_demo");
   const fs = require("fs");
   const validator = EJSON.parse(fs.readFileSync("mongodb/validators/demo_profiles.json","utf8"), {relaxed:false});
   demo.createCollection("demo_profiles", {validator, validationLevel:"strict", validationAction:"error"});
   demo.runCommand(JSON.parse(fs.readFileSync("mongodb/validators/demo_sync_role.json","utf8")));
   demo.createUser({user:"movie_demo_sync", pwd:passwordPrompt(), roles:["demoProjector"]});
   ```

   Inspect the installed validator, role and account. Keep the admin credential out of application configuration. On subsequent starts select this same verified directory and run only the `mongod --auth` invocation. A partial setup requires inspecting the existing objects before resuming. [Collection validator](../mongodb/validators/demo_profiles.json) · [Exact collection role](../mongodb/validators/demo_sync_role.json)

3. **Private configuration.** Preserve the existing catalogue settings in the ignored repository-root `.env`. Fill the three new password values locally. The existing environment overrides corresponding file values. The demo uses the catalogue MySQL host/port, the fixed `movie_demo` schema and fixed account names. Its Mongo client connects directly to 127.0.0.1 with SCRAM credentials supplied separately from the catalogue URI.

   | Settings | Expected value |
   | --- | --- |
   | `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` | Existing local SQL settings, schema `movie_industry_db`, user `movie_app` |
   | `MONGODB_URI`, `MONGODB_DATABASE` | Existing imported instance URI and `movie_industry_db` |
   | `DEMO_MYSQL_WRITER_PASSWORD`, `DEMO_MYSQL_SYNC_PASSWORD` | The corresponding restricted SQL logins' passwords |
   | `DEMO_MONGO_PORT`, `DEMO_MONGO_SYNC_PASSWORD` | Dedicated instance port (default 27018) and its `movie_demo_sync` password |

4. **Activate locally.** Obtain approval for the designated single-operator loopback session. Start the catalogue services and dedicated Mongo process. Stop the previous Flask listener on port 5000 in its own terminal, then run:

   ```powershell
   & '.\.venv\Scripts\python.exe' run_app.py --demo
   ```

   Startup checks both SQL logins, schema names, common SQL server identity, demo view access, separate Mongo process identities, rejection of anonymous reads, the sync identity's exact effective privileges and collection presence. Then it enables the existing CSRF-protected forms. The launcher performs only reads during activation. A refusal means to inspect the setup locally and restart. Open <http://127.0.0.1:5000/demo-movies> and <http://127.0.0.1:5000/health>. Health displays the catalogue connections. A verified demo revision on the detail page confirms the demo connections.

## Verification and recovery

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test_app*.py' -q
& '.\.venv\Scripts\python.exe' tests\verify_separate_demo.py
```

122 focused application tests passed, including the new launcher refusal test. The native verification used disposable MySQL 8.4.13 with distinct catalogue/demo schemas and two MongoDB 8.0.34 processes. The application used the restricted accounts throughout the CRUD workflow. It verified catalogue-only search and profile reads, identical results for all five dashboards, SQL-only and Mongo-only ID collisions, denied direct writes, duplicate submissions, stale edits and rejection of imported edits/deletes. After the authenticated process stopped, SQL committed revision 3 while the imported Mongo profile remained readable. Restart and retry acknowledged revision 3. Deletion advanced to revision 4 and a delayed projection could not overwrite its tombstone.

For the approved smoke test use one new synthetic title. Confirm revision 1 in SQL and Mongo, absence from ordinary title search, revision 2 after one edit, and an acknowledged tombstone after confirmed deletion. For a pending revision restore the dedicated Mongo instance on its original port and directory, reload the demo detail page and submit **Retry synchronisation**. For an uncertain SQL commit check the existing ID before resubmitting. Inspect a conflicting or newer Mongo revision under operator control. Keep both tombstones.

To resume ordinary read-only startup, stop the demo Flask process and run `& '.\.venv\Scripts\python.exe' run_app.py`. Keep demo data and grants available for review or separately approved retirement. Provisioning a different target, credential distribution and restore verification remain operator responsibilities.

An approved local operator can also retry one known ID from the project root using the same preflight and reconciler as the web action:

```powershell
$demoId = Read-Host 'Demo movie ID to reconcile'
& '.\.venv\Scripts\python.exe' -c "import sys; from app import create_app; from app.demo_setup import activate_demo; a=create_app(); activate_demo(a); print(a.extensions['demo_services'][1].sync_one(int(sys.argv[1])))" $demoId
```

## Changed files

- Application wiring and configuration: `app/demo_setup.py`, `app/config.py`, `app/demo_ui.py`, `app/demo_sync.py`, `run_app.py`, `.env.example`.
- Provisioning definitions: `sql/proposals/stage4d4_separate_demo.sql`, `mongodb/validators/demo_sync_role.json`. The header of `sql/proposals/stage4d1_demo_movies.sql` now labels it as historical.
- Verification: `tests/verify_separate_demo.py`, the schema guard in `tests/verify_demo_mysql.py`, and the opt-in launcher test in `tests/test_app_config.py`.
- Operator documentation: [user manual](user_manual.md) and [local recovery runbook](live_integration_recovery.md).
