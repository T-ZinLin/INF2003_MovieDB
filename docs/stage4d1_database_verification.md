# Stage 4D-1 native MySQL verification

**Result.** The corrected proposal passed on MySQL Community Server 8.4.13
for Windows, using InnoDB and Connector/Python. The original proposal failed
the ownership checks below. Only the corrected version is a deployment candidate.

**Isolation.** The verification script initializes an empty data directory, starts
the installed binary with `--no-defaults`, disables MySQL X and binary logging,
and binds to an ephemeral loopback port. Before installing anything it checks the
server UUID, datadir, PID file, process ID, port, bind address and initial schema
list. The final run used schema `demo_crud_verify` on `127.0.0.1:55617`,
UUID `ed5f9a55-d90e-11f1-8719-c87f5404791d` and directory
`%TEMP%\inf2003-4d1-nmpj9jai\data`. It used the project table definitions and
a handful of synthetic records. Scratch instances, credentials and files were
removed. Production and the application configuration were outside the test.

## Defect reproduced and corrected

With the original grants, MySQL rejected direct Movie updates (1142) but
accepted an INSERT through the creation view and a subsequent UPDATE through
the edit view **with zero registry rows**. The writer could also insert a Movie
at a retired ID and clear the deletion flag directly. Its revived row still had
the tombstone's revision 2. Application checks alone could be skipped in SQL.

The revised proposal keeps the marker and registry. The writer gets SELECT on
the joined `Demo_Movie` view and EXECUTE on `demo_movie_write`. SHOW GRANTS
confirmed exactly those privileges plus global USAGE. Both objects use
`SQL SECURITY DEFINER` and a dedicated locked account with object-level grants.
The procedure checks the marker, active registry and revision under row locks.
It rejects unsafe session settings and rolls back failed calls. Python calls it
with bound parameters and retains the commit boundary. The reader had schema
SELECT and global USAGE. Neither test login received a global write grant.

| Native check | Observed result |
| --- | --- |
| Migration and normal CRUD | Instant column addition succeeded. Create, read, partial update and delete committed. Leap date, maximum signed Int64 budget, exact decimal rating and explicit NULL round-tripped. |
| Effective permissions | Direct Movie UPDATE/DELETE, marker change, REPLACE/upsert, view writes and registry changes were denied. The reader could neither CALL the procedure nor UPDATE Movie. |
| Ownership and reuse | Low imported ID, demo-range imported ID with a forged registry entry, and marked Movie without a registry all rejected edits. The reader-facing demo view excluded them. A tombstone prevented recreation and rejected a late update. |
| Atomic failure | A duplicate Movie PK rolled back the preceding reservation. A revision CHECK failure rolled back an already-executed title change. An existing genre FK blocked deletion and preserved the movie, link and revision. Disabling FK checks caused the procedure to reject the call. |
| Two competing edits | An independent observer saw an InnoDB lock wait and the old committed state. On release, one edit committed and the other rejected its stale revision. The revision advanced once. |
| Timeout and deadlock | A one-second wait returned 1205 and rolled back an earlier change in the same transaction. Two sessions locked two IDs in opposite order. One returned 1213, the survivor committed, and both records had exactly one increment. A fresh edit after lock release succeeded. |
| Lost acknowledgement | The connector sent real COMMIT. A second session observed revision 1 before the test closed the writer socket without reading the reply. The repository returned an uncertain outcome with the ID. A new connection found exactly one committed movie, without replaying CREATE. |

## Catalogue visibility and recovery

The current title search returned the new demo by prefix. Its release year gained
one movie, one known budget and 123 in reported budget. Deletion restored the
original financial totals. In the same fixture the genre/date filter, both
rankings and four other view results matched their earlier outputs. Genre,
company, country and language reports depend on junctions. Demo CRUD currently
creates none. Top rated requires 100 votes and highest revenue requires positive
revenue. Neither field is editable. Future links or additional editable fields
would change eligibility. Undated demos also enter the financial view’s NULL-year
group. The browser's bounded year filter excludes that group.

The existing profile reader uses the imported Mongo collection by ID. Before
projection a new demo ordinarily yields a missing profile, and an ID already
present there could resolve to the wrong document. **Recommended deployment
policy:** keep ordinary discovery and all five analytics imported-only through
an explicit `app_owned = FALSE` catalogue boundary, including optimized
queries that read base tables. Keep demo reads in the separate demo workflow.
Approve and verify that policy before live writes.

The SQL transaction leaves revision 1 pending on create, advances the revision
on edits and retains it on deletion with `is_deleted=1`. This supports a later
reconciler that compares revisions by ID, writes only shared Mongo fields, and
acknowledges the matching SQL revision after Mongo succeeds. A persistent Mongo
tombstone fences delayed updates. Equal-revision retries must compare content,
including deletion status, before acknowledgement. Optional Mongo metadata
remains separately owned. The MySQL checks exercised the durable SQL state;
Mongo projection and retry handling remain design-only.

The 105 focused application tests passed alongside the native checks.
To reproduce the isolated checks from the repository root:

```powershell
& '.\.venv\Scripts\python.exe' tests/verify_demo_mysql.py 'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqld.exe'
```

Live migration, account provisioning, imported-only filtering, collision checks
against Mongo and reconciliation still require approval. Instant DDL on this
small fixture establishes syntax and behaviour, not eligibility or lock time on
the populated table.
