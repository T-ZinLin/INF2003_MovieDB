# Stage 4D-2 — Demo movie synchronisation and recovery

**Ready for review.** MySQL owns the four editable fields, identity, revision and deletion state.
MongoDB owns optional profile metadata. Each store commits independently. The SQL registry
retains the work to do if the process stops between commits.

## Running one operation or a recovery batch

The private [sync module](../app/demo_sync.py) takes a factory for fresh, restricted MySQL
connections and a PyMongo Database. No startup hook, route or scheduled job invokes it.
For an approved caller, after a CRUD method has returned successfully:

```python
sync = DemoSync(sync_connection_factory, mongo_database)
result = sync.sync_one(movie_id)             # ID returned by create, or the edited/deleted ID
results = sync.reconcile(after_id=0, limit=20)
```

The batch reads a committed snapshot of pending registry rows in ascending ID order.
The limit is 1–100. Continue with the last returned ID, including after an individual
failure. Start a later sweep at zero to revisit failures and newly pending lower IDs.
If the initial SQL read fails, the call raises before writing to Mongo. Each returned
result contains the ID, observed revision and status. A single-ID call also verifies
an already acknowledged record. The pending sweep alone cannot discover all stored drift.

| Operation | Behaviour |
| --- | --- |
| Create | Check the SQL registry and marker, and look for an imported Mongo document at the same ID. Insert in `demo_profiles` under BSON Int64 `_id`. A duplicate insert race rereads the winning document. |
| Update | Apply the latest snapshot to an older owned document with an atomic revision predicate. Dates map to UTC midnight, budget to Int64 or null, and vote average to Decimal128 or null. Dotted updates preserve unrelated fields, including nested metadata. |
| Delete | A valid SQL tombstone requires a retired registry entry and an absent Movie. Write an owned tombstone even if create never reached Mongo. Remove the four shared fields and keep the ID, revision, deletion flag and optional metadata. Active-profile reads must require `is_deleted: false`. |
| Retry | An equal revision with identical shared BSON values can be acknowledged without another profile write. A later Mongo revision, divergent equal-revision payload, invalid ownership, imported-ID collision or attempted resurrection is reported. Conflicts need inspection before repair. |

The [SQL addition](../sql/proposals/stage4d2_demo_sync.sql) leaves the CRUD grants intact.
A separate login reads `Demo_Sync_State` and calls `demo_sync_ack`. The procedure advances
`synced_revision` only while ownership is valid and the current revision equals the one
just applied. Concurrent acknowledgement of the same revision is idempotent. The worker
is a trusted acknowledger. Only call the procedure after a journal-acknowledged Mongo write
or a verified match. After an uncertain SQL commit, re-read the state. A successful earlier
commit removes the row from the pending set, while a failed one leaves it available to retry.

An imported-ID collision or malformed ownership must be investigated in both stores.
For equal-revision drift, compare the SQL-owned fields and deletion status, preserve
Mongo-owned metadata and use an authorised revision advance for repair. Never physically
purge a tombstone while an older delivery could still arrive.

## Isolated verification

The [native runner](../tests/verify_demo_sync.py) used MySQL 8.4.13 and standalone MongoDB
8.0.34 on separate loopback listeners with fresh data directories and synthetic records.
The final run used ports 51796 and 51801. It validated server identities before installing
fixtures and cleaned up both instances. Mongo ran without authentication in the disposable
fixture. The strict validator and the MySQL sync-login grants were exercised directly.

- Stopping Mongo after SQL committed left revision 2 pending at acknowledgement 1.
  Restarting Mongo on the same disposable files recovered revision 2 with metadata intact.
- Revoking the test login's acknowledgement privilege left an already-applied Mongo
  revision pending. Restoring the grant let the retry verify and acknowledge that document.
- A concurrent SQL delete between the Mongo update and acknowledgement rejected the old
  acknowledgement. The next batch applied the tombstone. Delayed updates, duplicate
  deliveries and a delete before first projection all preserved one document per ID.
- The maximum signed Int64 budget, leap-day date, exact decimal, zero rating and
  explicit NULLs round-tripped. Existing imported documents survived collision checks.
  Tests also exercised divergent payloads, ownership corruption, bounded continuation
  and rejection of malformed documents. All **111 focused application tests** passed.

## Catalogue policy and plan impact

Ordinary discovery, rankings and industry reports show imported TMDB records. Only the
dedicated demo workflow shows demo movies. Deploy the query changes alongside the marker
and before enabling writes. Current discovery SQL still targets the pre-migration schema.

| Read path | Minimum change for deployment |
| --- | --- |
| Title search, genre/date and both rankings | Apply `m.app_owned = FALSE` at the Movie read. Retain ordering, limits and eligibility. The disposable title-prefix plan retained its title-index range scan. |
| Genre/year and financial/year | Filter Movie before genre grouping or financial aggregation. This also excludes undated demos from the financial NULL-year bucket. |
| Company, country and language | Count only links to imported movies, both in the three views and in the optimized dashboard ranking **before LIMIT**. Use the same eligible links for detail aggregates. Preserve left joins from labels so a label with zero eligible movies remains representable. |
| Mongo profiles | Keep ordinary reads scoped to `movies`. A dedicated demo read must verify SQL ownership and active state, then require the matching revision and a visible `demo_profiles` document. Show pending if Mongo lags. This immediately hides SQL-deleted profiles during an outage. |

Filtering only the final five rows can give the wrong ranking. A disposable EXPLAIN of
the country count phase changed from a covering junction-index scan to that scan plus a
Movie primary-key lookup per link. The company and language count-first queries face the
same risk. Check estimated plans on representative data and run bounded parity and
deadline checks before release. Keep the existing ten-second caps. The fixture establishes
the access-path change, not catalogue-scale timing.

## Deployment checklist — awaiting approval

1. The read-only inspection of the populated `Movie` found MySQL 8.4.13, InnoDB DYNAMIC,
   16 KiB pages, 19 existing columns, no FULLTEXT index and no ownership marker. The
   representative schema accepted the exact `ALGORITHM=INSTANT` addition. The application
   account received error 1227 on internal InnoDB metadata. Have the DBA confirm the
   tablespace, internal limits and `TOTAL_ROW_VERSIONS < 64`. Production eligibility
   remains conditional. [MySQL 8.4 instant column operations](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html)
2. Verify a recoverable backup, inspect metadata-lock holders and bound the session's
   metadata lock wait. Even instant DDL needs a metadata lock. Require explicit INSTANT
   and stop on rejection. DDL commits separately, so inspect each installed object before
   resuming a partial migration. If rollback is needed, disable writers first and retain
   ownership and tombstones until all demo records are accounted for.
3. Review and apply the 4D-1 and 4D-2 proposals in order, with the locked definer and
   separate CRUD and sync accounts. Verify effective grants. Create the dedicated Mongo
   collection using the [Extended JSON validator](../mongodb/validators/demo_profiles.json)
   with strict validation and rejection on error. Scope the sync identity to find-only
   access on `movies` and find/insert/update on `demo_profiles`. Verify Mongo authentication
   and these roles before deployment. Keep unrelated metadata editors away from owned fields.
4. Enforce and test the catalogue policy. Check candidate IDs against imported Mongo
   records before SQL CREATE and fail closed if unavailable. Keep imports frozen or coordinate
   future imports against the permanent registry. Approve connection secrets, retry ownership,
   conflict review and a bounded smoke test before enabling any live write.
