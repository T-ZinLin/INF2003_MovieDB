# Retained MongoDB indexes

After a **fresh, validated import has been published** as `movie_industry_db.movies`,
run from the repository root in PowerShell:

```powershell
$mongoShell = "$env:LOCALAPPDATA\Programs\INF2003-MongoDB\mongosh-2.14.1-win32-x64\bin\mongosh.exe"
$mongoUri = 'mongodb://127.0.0.1:27017/?directConnection=true&serverSelectionTimeoutMS=5000'
& $mongoShell $mongoUri --norc --quiet --file mongodb/indexes/create_indexes.js
```

The loader intentionally creates only `_id_`. This separate, idempotent script
reproduces the **three retained Stage 3D-C secondary indexes** using their live
names, ordered keys, directions, version 2 and simple/binary collation. Matching
indexes are reused; only missing indexes are built, serially with a 120-second
server cap per build. No title index is created. See the existing
[performance report](../../docs/stage3dc_mongodb_performance.md) for definitions,
storage costs, measurements and limitations.

The script requires an existing collection and does not validate or publish an
import. It checks all named/key conflicts before building anything and stops on
drift instead of replacing indexes. It never drops indexes, touches `_id_`, changes
collection options or writes movie documents. Unrelated indexes are left intact.
If a build fails, inspect its error and live index metadata before rerunning;
successfully completed indexes are reused. The script is not a transaction.

Closeout checks: targeted offline guards (`node tests/test_mongodb_indexes.js`)
passed; two live runs reused all three indexes with zero builds. Before/after
metadata confirmed identical indexes, collection options, document count and size.
No extra collections or indexes were created to test setup.
