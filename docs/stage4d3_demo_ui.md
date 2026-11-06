# Stage 4D-3 · Local demo movie workflow

Ready for review, 6 November 2026. Normal Flask startup shows an approval notice at
`/demo-movies`. All demo writes in this verification went to fresh, disposable
servers. No migration, view, index, account or grant was applied to the populated databases.

## Try it

From the project root, with the existing virtual environment and local MySQL 8.4
and MongoDB 8 server executables installed:

```powershell
& '.\.venv\Scripts\python.exe' tests\verify_demo_ui.py --serve
```

Open <http://127.0.0.1:5002/demo-movies>. Select **Create movie**, enter a title
and optionally a date, positive whole budget and vote average (0–10, up to three
decimal places). **Edit movie** can also clear optional fields. To try a stale
edit, open the same edit form in two tabs, save one, then submit the other.
**Delete movie** requires a separate confirmation. Ctrl+C stops the launcher
and removes the disposable data. For nonstandard installations, supply
`--mysqld PATH --mongod PATH`. The launcher accepts executable paths, not database URLs.
Omit `--serve` to run the automated outage and recovery demonstration instead.

## How requests work

- `app/__init__.py` registers the demo blueprint with `DEMO_WRITES_ENABLED=False`.
  Both a literal boolean true and explicitly injected services are required.
  Neither normal startup nor a value in the environment installs these services.
  The disposable launcher verifies server identities before provisioning. The
  blueprint checks the SQL schema and authenticated writer/sync account on **each**
  new connection. It never falls back to the catalogue account. Mongo demo access
  is also restricted in the wiring to the disposable schema. Local peer and Host
  checks reject remote or forwarded requests. Do not proxy the development service.
- `app/demo_ui.py` handles the list, create, detail, edit, delete and single-ID
  reconciliation forms; `app/templates/demo/` renders them and `base.html` adds navigation.
  The list reads at most 21 owned registry rows to display 20 and a continuation.
  All mutations require POST and a session CSRF token. Create forms reserve a
  random high-range ID using a signed, session-bound ticket expiring after one hour.
  Imported Mongo ID preflight fails closed; the permanent SQL registry makes
  replaying the same create form harmless, including after deletion. A new form
  is a distinct create. Successful POSTs redirect with 303. No GET performs a mutation.
- `app/demo_movies.py` supplies protected IDs and distinguishes stale revisions
  from constraint failures. SQL owns the movie and its revision; its transaction
  commits **before** synchronisation. A lost commit acknowledgement offers an ID
  to check, without replaying the write. Foreign keys and the stored procedure
  remain authoritative even if the browser submits a forged form.
- `app/demo_sync.py` reads owned registry states and checks the projected shared
  fields before displaying an active profile. The existing reconciler writes a
  revision to `demo_profiles`, then acknowledges that revision in a separate SQL
  transaction. A lower acknowledgement is **pending**. A failed attempt gives a
  retry notice; the contract has no persistent failure column. An acknowledged
  but missing, unavailable or inconsistent active document is not displayed.
  A deleted SQL row immediately hides the profile. Its registry entry and Mongo
  tombstone remain. **Retry synchronisation** re-reads one ID and is idempotent.
  There is no background worker or cross-database transaction.

## Verification

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test_app*.py' -q
& '.\.venv\Scripts\python.exe' tests\verify_demo_ui.py
```

121 focused Flask, repository, discovery and analytics tests passed, including
10 new HTTP boundary tests in `tests/test_app_demo_ui.py`. The separate native
runner `tests/verify_demo_ui.py` submitted Flask forms to the real repositories
using isolated MySQL 8.4.13 and MongoDB 8.0.34. Its observations:

| Operation | Observed state |
| --- | --- |
| Create, read and repeat POST | Server-assigned ID despite a submitted TMDB ID; one SQL registry row; matching Mongo revision 1, exact maximum signed 64-bit budget and Decimal128 rating. Duplicate returned 409. |
| Edit from two forms | Revision 2 acknowledged; cleared fields became null; zero rating retained. Stale revision 1 returned 409. |
| Stop MongoDB, submit edit | MySQL committed revision 3; last acknowledgement stayed at 2. Detail showed pending and the failed-attempt notice. |
| Restart same MongoDB, retry through form | SQL acknowledgement and visible document both reached revision 3. |
| Delete | Missing confirmation returned 400, stale confirmation 409. A fixture FK blocked deletion with no revision change. After removing only that synthetic link, deletion yielded revision 4 and a retained tombstone. Delayed revision 3 could not resurrect it. |
| Imported fixture and bad input | Edit/delete of fixture 7 returned 404; its SQL and Mongo content stayed intact. Invalid date and invalid CSRF created no registry entry. |

The normal preview also returned HTTP 200 for demo approval, title search,
genre/date discovery, rankings, analytics landing and health. Normal catalogue
reads are separate from the disposable services. None of the five dashboard
calculations or the live catalogue queries were changed.

## Imported-only deployment changes (proposed, not applied)

| Read path | Required change after the ownership marker exists |
| --- | --- |
| `app/movies.py`, `app/filters.py`, `app/rankings.py` | Add `m.app_owned = FALSE` on the Movie read for title prefix, genre/date and both ranking modes. Apply before ordering/limit; retain all eligibility, collation and tie-breakers. Update the corresponding standalone SQL examples as well. |
| `sql/views/analytics_views.sql`: genre/year, financial/year | Add the imported predicate on the genre view's Movie join and **inside** the financial view's Movie subquery, before aggregation including the undated bucket. |
| Company, country, spoken-language views | Add `AND m.app_owned = FALSE` to the final **LEFT JOIN Movie** condition. These views count non-null `m.movie_id` and aggregate Movie fields; labels with zero eligible movies remain present. |
| `app/analytics.py`: `COMPANY_SQL`, `_association_sql` | In **both** the ranking and detail phases replace each junction input with eligible links, e.g. `(SELECT j.* FROM Movie_Country j JOIN Movie m ON m.movie_id=j.movie_id WHERE m.app_owned=FALSE)`. Substitute Movie_Language and Movie_Company as appropriate. Left-join these links from labels; count eligible IDs **before HAVING, ORDER BY and LIMIT**, and use the same population for date/popularity/rating calculations. Reassess forced detail indexes with representative plans. |
| `app/profiles.py` | Continue reading imported `movies` only; never fall back to `demo_profiles`. Only the dedicated demo route reads the latter. |

On the synthetic schema, EXPLAIN FORMAT=TREE for **both** the country and
spoken-language count phases changed from a covering junction index scan to
that scan **plus one Movie primary-key lookup per link**. These were estimates
on a tiny fixture, not elapsed times or full dashboard plans. Catalogue-scale
performance is unverified.

## Approval gates before live deployment

1. Review a restorable backup and inventory the existing schema, IDs, views and
   indexes. Review the default-false ownership marker and permanent registry in
   the [CRUD proposal](../sql/proposals/stage4d1_demo_movies.sql). Coordinate future imports against reserved IDs.
2. Have a DBA confirm instant-DDL eligibility, internal row limits and
   `TOTAL_ROW_VERSIONS < 64`; check metadata lock holders and set a bounded
   session lock wait. Require explicit INSTANT and stop on rejection.
3. Keep writers disabled. Apply the reviewed CRUD then [sync proposal](../sql/proposals/stage4d2_demo_sync.sql)
   under change control. Verify locked definer, writer SELECT on its view plus
   EXECUTE on its procedure, and separate sync view/ack grants. Test denial of
   base-table DML and cross-role calls. Keep `movie_app` read-only.
4. Verify Mongo authentication, strict [collection validator](../mongodb/validators/demo_profiles.json)
   and credentials limited to find on imported movies and find/insert/update on
   demo profiles. The disposable Mongo test verifies validation, not production roles.
5. Deploy and compare the imported-only reads above before allowing writes.
   Compare IDs, order, counts, NULL buckets and averages for all five reports,
   including zero-count labels and a demo with synthetic links in staging.
6. Inspect full company, country and language plans on representative staging
   cardinalities. Measure both ranking and detail phases against the existing
   ten-second SQL deadlines; block release on timeout, changed results or
   unacceptable latency. No index changes are approved by this stage.
7. Treat DDL as independently committed. If interrupted, keep the flag off,
   inspect actual objects/definitions, grants and migration state against the
   proposals, then resume only the missing verified steps. Do not blindly rerun
   DDL, remove tombstones or reclassify surviving demo movies as imported.
8. Review live service wiring, secret handling, operator authentication and
   access control separately; this launcher is disposable-only. Stage the
   additive migration and reads with writes off. Enable only after explicit
   approval. To roll back, disable the writer first; retain the ownership filter,
   registry and tombstones until records and pending revisions are accounted for.
9. Following approval, smoke-test one owned ID through create → edit → retry →
   delete. Verify both acknowledgements, the tombstone, catalogue exclusion,
   imported ID rejection and read-only user grants; turn writes off on failure.
