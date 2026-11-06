# Stage 4D-1 movie CRUD foundation

The private repository accepts a factory for **fresh, dedicated MySQL connections**.
Flask does not construct it. Search, profiles and analytics continue to use the
existing read path. A live `SHOW GRANTS` check showed database-wide SELECT and
global USAGE for the application connection. The proposed writer has separate
credentials. No writer settings, HTTP mutation routes or Mongo writes are wired.

## Ownership and editable fields

On CREATE the repository generates a positive integer from **2^62 through
2^63−1** using 62 random bits. This fits MySQL unsigned BIGINT and BSON signed
Int64. Clients cannot supply a CREATE ID. The Movie primary key prevents a
collision with any imported row, even in that range. A permanent registry primary
key prevents reuse of a retired demo ID. Either duplicate aborts the entire
transaction. A fresh allocation is safe after a confirmed duplicate rollback.
Before eventually enabling CREATE, also check the imported Mongo collection by
candidate ID and fail closed on an occupied ID or unavailable check. Keep the
imported snapshot frozen while allocating. An independent future import needs
its own collision check against the registry.

The proposed invisible `Movie.app_owned` column defaults to false, including
for existing rows. The writer can read the joined ownership view and execute
one fixed write procedure. The procedure reserves every new ID and sets the
marker. UPDATE and DELETE require both ownership signals and the caller’s last
observed revision. A locked definer account holds the underlying table
privileges. The writer cannot change the registry or write directly to Movie
or the view. The registry retains deleted
IDs as tombstones, so it intentionally has no FK to a physically deleted movie.

| Editable field | Repository contract |
| --- | --- |
| `title` | Required on creation, nonblank UTF-8 text, at most 500 characters. Preserve spelling and literal text such as “None”. |
| `release_date` | Calendar date or strict ISO date string, years 1000–9999, or NULL. Project a known date to midnight UTC. |
| `budget` | Positive integer up to 2^63−1, or NULL. This is the intersection of the SQL unsigned amount and the existing BSON positive Int64 rule. Currency is unspecified. |
| `vote_average` | Exact 0–10 with up to three fractional digits, or NULL. Accept Decimal, a whole integer or a decimal string. Reject floats and excess scale. Preserve zero. |

Omitted optional fields start as NULL. On UPDATE an omitted field retains its
value and explicit `None` clears an optional value. Other Movie columns keep
their schema defaults on CREATE. The repository accepts no relationship or
provenance fields. Each of the four junctions has a composite primary key and
RESTRICT movie and lookup FKs. A linked demo movie therefore cannot be deleted
in this milestone. The whole transaction rolls back, preserving the links.
Lookup identifiers, ambiguous company strings and imported audit evidence stay
outside the editing workflow.

## MySQL transaction boundary

| Operation | Work within one explicit transaction |
| --- | --- |
| Create | The procedure reserves the ID in the registry and inserts the marked Movie. Revision starts at 1 and acknowledged Mongo revision at 0. Return the ID after commit. |
| Read | Read the four fields, ID and revision by PK through the joined view in a read-only transaction. Return no row for imported, missing or retired IDs. |
| Update | Lock the active registry and visible Movie using a joined `SELECT … FOR UPDATE`. Compare the expected revision, update only allowlisted fields and increment the revision. |
| Delete | The procedure takes the same locks, verifies the revision, deletes the marked Movie and increments the revision while setting the permanent tombstone. |

All values are bound parameters. Use a dedicated connection with autocommit
off and foreign-key and unique checks on. The procedure rolls back the whole
transaction on an exception, including direct CALLs. On a lock timeout or
deadlock, read the current revision before retrying. A lost COMMIT reply
produces `CommitUnconfirmed(movie_id)`. An authorised reconciliation operator checks that
ID’s registry revision, tombstone and current movie before issuing another
write, especially before a second CREATE. The repository never replays an
uncertain commit. A later HTTP adapter must retain the ID or a durable request
key across client retries before exposing retryable CREATE.

## MongoDB recovery design for later approval

Stage 4D-2 implements and tests the private reconciler described here. See the
[implementation report and deployment checklist](stage4d2_demo_sync.md) for its current status.

MySQL owns the shared movie fields and accepted relationship IDs. A MySQL commit
is durable independently of standalone MongoDB. `revision > synced_revision`
means the current desired state still needs projection. One registry row can
coalesce several edits. Show “saved in MySQL, profile pending” until acknowledged.

The existing strict imported-movie validator requires a positive BSON Long ID,
schema version 1, typed scalars and rating/financial containers, four typed arrays
and a source object with four raw strings. Runtime and financial amounts, when
present, must be positive. The importer also checks source and company parsing
provenance. For demo profiles, propose a **separate collection in the existing
database** with its own approved validator: the same BSON ID and shared field
types, an explicit demo marker, revision, deletion flag and optional Mongo-owned
metadata (for example notes). This avoids manufacturing raw ETL fields. The
future detail reader must route using the verified SQL registry, return a pending
state for an active unsynced profile, and hide tombstones. Existing imported
profiles keep their original IDs, source data and collection.

1. A local operator invokes reconciliation on pending IDs in bounded batches.
   Read the registry and shared fields together in one consistent MySQL snapshot.
   For create/update, write the desired shared fields to the demo collection
   under BSON Int64 `_id`. Update only the shared paths to preserve Mongo-owned
   metadata. For delete, write a hidden, versioned tombstone under the same ID,
   even if CREATE never reached Mongo. Remove the visible profile fields.
2. Use an atomic single-document write guarded by demo identity and an older
   revision. Insert on absence using the unique `_id`; on a duplicate race,
   reread the document. An equal revision with matching content is success.
   A newer revision wins. A missing marker, an imported-ID collision or divergent
   content at an equal revision requires reconciliation. The tombstone prevents
   a delayed update from resurrecting a deleted profile.
3. After an acknowledged write or verified match, conditionally set
   `synced_revision` to the observed revision only if the SQL revision still
   matches. Mongo downtime or a crash before acknowledgement leaves the ID
   pending. Retry by ID. A changed SQL revision sends the latest state through
   the same procedure. No daemon, distributed transaction or change stream is required.
4. For an audit, page by registry ID and compare owner, revision, deletion state
   and exact shared values in both stores. Also page the dedicated demo collection
   to detect orphan IDs. Flag unexpected records for review. For a reviewed
   repair, advance the MySQL revision and reproject its authoritative state.
   Scope all scans and repairs to demo records. Preserve Mongo-only metadata
   during repair and keep imported records outside reconciliation.

## Approval and verification

The [corrected SQL proposal](../sql/proposals/stage4d1_demo_movies.sql) passed
[native MySQL verification](stage4d1_database_verification.md). It adds one
invisible column using instant DDL, a registry, a read view and a procedure.
Select the intended schema explicitly. A DBA must approve the target table's
instant-DDL eligibility, schema validation, locked definer and object grants
before deployment. Keep the ordinary application account read-only. Approve
the catalogue visibility policy and recovery workflow before enabling writes.
The future reconciler needs separate authority for revision acknowledgement
and the demo collection.
