# MongoDB local setup — Stage 3B

> This page records the historical Stage 3B installation. The imported dataset now exists. For restarting the existing catalogue and authenticated demo instances, use the [13 November integration recovery runbook](live_integration_recovery.md); do not recreate storage or rerun imports.

**Completed 2 November 2026 (Singapore). Stage 3C may begin when authorised.**
Stage 3A's [document model](mongodb_document_model.md) was approved. This stage
sets up the environment only; its original implementation roadmap's loading work
is deferred to Stage 3C. No TMDB records or production collections/indexes exist.

## Installed environment

Initial checks found no MongoDB binaries on PATH, MongoDB service/process, registered
installation or installation in the checked standard locations. PyMongo was absent
from the checked Python 3.12, 3.13 and bundled Codex Python environments.

| Component | Installed / reused | Location |
| --- | --- | --- |
| Host | Windows 11 Pro, x64 (reported build 26300) | Local Windows development machine |
| MongoDB Community Server | **8.0.34**, new ZIP installation | `%LOCALAPPDATA%\Programs\INF2003-MongoDB\mongodb-win32-x86_64-windows-8.0.34\bin\mongod.exe` |
| MongoDB Shell | **2.14.1**, new ZIP installation | `%LOCALAPPDATA%\Programs\INF2003-MongoDB\mongosh-2.14.1-win32-x64\bin\mongosh.exe` |
| Python | **3.12.10**, reused installed interpreter | `C:\Users\thawz\AppData\Local\Programs\Python\Python312\python.exe` |
| PyMongo | **4.19.0**, project-local virtual environment | `C:\UNI WORK\INF2003_MovieDB\.venv\Scripts\python.exe` |
| Required driver dependency | **dnspython 2.9.1** | Same `.venv`; no optional extras installed |

MongoDB 8.0 is a supported Windows 11 line, with server lifecycle through
31 October 2029; 8.0.34 was the current 8.0 Windows patch in the official download
manifest at setup. This conservative choice supports the approved BSON model.
Sources: [Windows support](https://www.mongodb.com/docs/v8.0/tutorial/install-mongodb-on-windows/),
[server lifecycle](https://www.mongodb.com/legal/support-policy/lifecycles),
[official server manifest](https://downloads.mongodb.org/current.json).
The shell came from the [official 2.14.1 release](https://github.com/mongodb-js/mongosh/releases/tag/v2.14.1).
PyMongo 4.19.0 requires Python 3.11+ and supports MongoDB 8.0; the installed
combination also passed live verification. [Driver package](https://pypi.org/project/pymongo/4.19.0/).

Both ZIP SHA-256 hashes matched the publishers' metadata before extraction:

```text
MongoDB: 6b021a0864494e4decf278b36477a29eb36072432773e4e62c2f42c302630db0
mongosh: be58d3c67a2bca990c790b359c99fa9b5da1b12bb5b01e8442bea5998b1a38e2
```

No elevation, Windows service, scheduled task, firewall rule or global PATH change
was needed. Existing Visual C++ runtime DLLs were reused. The ignored `.venv`
contains the driver without changing global Python packages. No Compass or separate
database tools were installed.

## Connection and configuration

- URI: `mongodb://127.0.0.1:27017/?directConnection=true`.
- Standalone server, bound explicitly to IPv4 loopback only; no replica set.
- Authentication and TLS are disabled for this local development instance. No
  credentials were created or saved. Local processes can access it; do not expose
  this configuration on a network.
- Future database name: `movie_industry_db`; **not created**. A connection URI may
  later include this name without materialising a database until data is written.
- Runtime root: `C:\Users\thawz\AppData\Local\INF2003-MovieDB\mongodb`.
- Configuration: `mongod.cfg`; storage: `db\`; log: `log\mongod.log`, all under
  that runtime root, outside the repository.
- WiredTiger cache: **2 GiB**, limiting its cache footprint while MySQL and other
  applications share the machine. This is not a total-process memory limit.

The installed configuration is:

```yaml
storage:
  dbPath: 'C:/Users/thawz/AppData/Local/INF2003-MovieDB/mongodb/db'
  wiredTiger:
    engineConfig:
      cacheSizeGB: 2
systemLog:
  destination: file
  path: 'C:/Users/thawz/AppData/Local/INF2003-MovieDB/mongodb/log/mongod.log'
  logAppend: true
net:
  bindIp: 127.0.0.1
  port: 27017
security:
  authorization: disabled
```

## Start, connect and stop

The server was left running. It is a user process, **not an automatic-start
service**; start it again after reboot/logoff. Use ordinary PowerShell. Define:

```powershell
$mongoTools = "$env:LOCALAPPDATA\Programs\INF2003-MongoDB"
$mongoRuntime = "$env:LOCALAPPDATA\INF2003-MovieDB\mongodb"
$mongoShell = "$mongoTools\mongosh-2.14.1-win32-x64\bin\mongosh.exe"
$mongoUri = 'mongodb://127.0.0.1:27017/?directConnection=true'
```

Connect/check first; start only when this instance is stopped:

```powershell
& $mongoShell $mongoUri --norc --quiet --eval 'db.runCommand({ping:1})'
Start-Process -FilePath "$mongoTools\mongodb-win32-x86_64-windows-8.0.34\bin\mongod.exe" -ArgumentList @('--config', ('"' + "$mongoRuntime\mongod.cfg" + '"')) -WindowStyle Hidden
```

Do not run a second server against the same data directory. To stop this instance
gracefully (the shell connection may close during shutdown):

```powershell
& $mongoShell $mongoUri --norc --quiet --eval 'db.getSiblingDB("admin").shutdownServer()'
```

Python connectivity, without activating the virtual environment:

```powershell
& 'C:\UNI WORK\INF2003_MovieDB\.venv\Scripts\python.exe' -c "from pymongo import MongoClient; c=MongoClient('mongodb://127.0.0.1:27017/?directConnection=true',serverSelectionTimeoutMS=5000); print(c.admin.command('ping')); c.close()"
```

To recreate the driver environment if needed, use the reused Python 3.12 interpreter
to create `.venv`, then install `pymongo==4.19.0 dnspython==2.9.1` with that
environment's `python -m pip`. Do not install the unrelated standalone `bson` package.

## Verification and remaining scope

- `mongod --version`, `mongosh --version` and Python package versions verified.
- mongosh and PyMongo pings succeeded; both reported server **8.0.34**.
- Effective server configuration confirmed loopback, port, storage path and 2 GiB
  cache. The server log confirmed its listening address. Windows TCP inventory did
  not expose the listener in this execution context; live connections and server
  configuration/logs provided the verification instead.
- One synthetic document was inserted, retrieved and deleted using PyMongo in
  `inf2003_stage3b_scratch_00aadccaea624020b46d459e38277d13.probe`.
  Int64 (including an amount above 32-bit range), exact Decimal128, BSON null,
  a pre-1970 UTC date and a nested array survived the round trip.
- The scratch database was dropped in cleanup and the original database list was
  restored: **`admin`, `config`, `local` only**. No movie collection or custom index
  was created; the scratch collection's automatic `_id` index disappeared with it.

**No setup blocker remains.** Stage 3C can implement and validate the future
1,499,494-document load. The machine had approximately 71 GiB free before setup;
actual document/index/staging sizes and free space must be checked for that load,
so setup success is not a capacity or performance certification. Title-search
comparison semantics remain future query work. MySQL, SQL files, ETL and processed
datasets were not modified, and no loader or analytics were implemented.
