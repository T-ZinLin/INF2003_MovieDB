# UI-5 — Demo CRUD redesign and final UI review

Completed 13 November 2026, after the user's visual approval of UI-2, UI-3 and
UI-4. Frontend implementation and targeted checks are complete; ready for visual
review. Stop here: Stage 4E and final submission preparation have not begun.

## Interface changes

- An editorial workspace heading clearly separates demonstration records from
  the imported catalogue. The movie register is a semantic table with full demo
  IDs, release dates, current/acknowledged revisions, labelled status indicators
  and explicit Create, View, Edit and Delete links. Deleted records retain their
  identity and View action. Pagination and page-local record counts are accurate.
- Create/edit forms reuse the existing controls, surface and burgundy action
  styles. Required/optional labels, field hints, grouped information and a short
  save/synchronisation explanation improve readability. Cancel remains separate
  from the primary action. Submitted values, reservation tickets and original
  revisions remain intact on validation errors, including a submitted zero.
- Details separate the saved MySQL record from the MongoDB profile. Revision
  acknowledgements are explicit. A missing/unavailable profile shows verification
  feedback instead of a synchronised badge. Retry remains the original CSRF-bound
  POST. A successful MySQL save and failed sync remain two separate notifications.
- Delete confirmation identifies the movie and form revision, explains the
  reserved ID/tombstone, and retains the required confirmation checkbox. Stale
  forms, blocked writes, expired forms, unavailable records/services and uncertain
  commits use the existing messages with clear reload/list recovery actions.
- The disabled workspace explains that editing is unavailable and links to movie
  discovery. It contains no write forms or fabricated records.

No routes, Python, SQL, schemas, credentials, transactions, synchronisation logic,
ownership checks, CSRF rules or database configuration were changed. No framework,
dependency or application JavaScript was added. Earlier UI-stage edits are retained.

## Files changed in UI-5

| File | Change |
| --- | --- |
| `app/templates/demo/layout.html` | Workspace context and accessible notifications |
| `app/templates/demo/_macros.html` | Labelled acknowledgement/deletion badges |
| `app/templates/demo/index.html` | Register table, actions, pagination and empty state |
| `app/templates/demo/form.html` | Grouped create/edit forms and revision guidance |
| `app/templates/demo/detail.html` | Source/profile comparison and recovery controls |
| `app/templates/demo/delete.html` | Explicit deletion confirmation |
| `app/templates/demo/disabled.html` | Editing-unavailable state |
| `app/templates/demo/message.html` | Conflict/error recovery presentation |
| `app/static/app.css` | Appended rules scoped to `.demo-page` |
| `docs/project_status.md` | UI-4 approval, UI-5 completion and integration status |
| `docs/ui5_review.md` | This handoff |

## Verification

- **122 existing application tests passed.** Command:
  `& .\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_app*.py'`.
  Existing suites cover validation, CSRF/session binding, disabled writes,
  ownership restrictions, revisions, transaction contracts and synchronisation.
- **29 isolated route-rendered fixture states** reused `DemoUITests` mocks. They
  cover enabled/disabled/empty/paginated registers, forms, validation, stale edits
  and deletes, constraints, ownership, expired CSRF, uncertain commits, service
  errors, sync failure/retry, verified/missing/unavailable profiles, tombstones,
  long titles, large IDs/amounts, zero ratings and missing metadata. No fixture
  records were inserted into either database or added to the running application.
- Temporary assertions verified submitted values/tickets/revisions, escaping and
  sanitised errors. Invalid forms and CSRF failures performed no mocked writes.
  Successful create/edit/confirmed-delete called their write and sync once and
  retained the existing HTTP 303 redirect. These are mocked route checks, not
  new live cross-database integration evidence.
- **145 layout checks:** every fixture at 1440, 1024, 768, 390 and 320px. No
  whole-page horizontal overflow. Register columns remain available through a
  labelled, focusable horizontal scroll region; keyboard ArrowRight was verified.
- axe WCAG A/AA checks at 1440/390px found **zero violations** in all 29 states;
  there were **no browser JavaScript errors**. Native required-title/rating-range
  validation and delete checkbox validation passed. Menu opening, Escape closing
  and focus restoration passed. Final notification/profile wording was rechecked
  at 1440/320px. List, create, edit, delete and detail remained usable without JS,
  with all six navigation links visible. Targeted checks are not a full accessibility
  certification or a screen-reader audit.
- Status text contrast is approximately 9.06:1 (synchronised), 8.43:1 (pending)
  and 8.97:1 (deleted); delete-button text is 6.93:1. Status is communicated with
  text as well as colour. Existing visible keyboard focus styles are retained.
- Visual inspection covered desktop/mobile lists, forms, details, delete,
  unavailable, conflict and save/sync-failure states.
- **UI-2/UI-3/UI-4 remain visually unchanged.** Desktop/mobile comparisons covered
  homepage, search, filters, both rankings, profile/error, analytics directory
  and all five populated dashboards: 26 comparisons across 13 cases. All matched
  pre-UI-5 CSS after allowing one mobile company chart to finish resizing/animating.
  No regression-page axe violations, JS errors or page overflow were observed.
  The prior stylesheet remains an exact prefix of the current file. All additions
  are demo-scoped; approved templates and chart code were not edited in UI-5.
- `git diff --check` passed. No commit or push was made.

## Live integration limits

The existing **read-only** `activate_demo` check still returns:
“Demo activation refused. Check targets, identities, grants and provisioning.”
The precise underlying cause was not isolated in this frontend stage. No check
was bypassed and no service, credentials, grants, database or security setting
was changed. Live CRUD writes and live sync recovery were therefore not exercised.

Current live GET checks returned HTTP 200 for homepage, search, filtering, both
rankings and the analytics directory. The Inception catalogue profile returned
HTTP 503; both its live error screen and the existing populated profile fixture
were reviewed. The earlier successful MongoDB restart is historical evidence,
not evidence of current availability. Populated analytics regression checks used
saved UI-4 live results, avoiding another round of analytical queries.

Bootstrap retains its existing CDN dependency. Narrow registers scroll to keep
all fields and actions available. No unresolved layout issue remained in the
reviewed cases; current database availability/activation remains an integration
limitation rather than a frontend fix.

## Review instructions

The current normal preview is <http://127.0.0.1:5004/demo-movies> while its process
is running. This correctly shows the disabled state. Use the global navigation
to review the approved pages. Hard-refresh after CSS changes; restart Flask after
template changes because the non-debug server caches templates.

To use the normal launcher from the repository root after stopping your existing
port-5000 Flask instance:

```powershell
& '.\.venv\Scripts\python.exe' run_app.py
```

Open <http://127.0.0.1:5000/demo-movies>. If the separately approved stores are
available and existing activation checks pass, the existing command is:

```powershell
& '.\.venv\Scripts\python.exe' run_app.py --demo
```

The launcher refuses activation when checks fail; do not bypass them for review.
When enabled, inspect the list, Create form, a record's View/Edit/Delete pages,
revision details, and synchronisation feedback. Create/edit/delete submissions
operate on real demonstration records and are not required just to inspect layout.

For reviewing the enabled design without live activation, use the explicitly
labelled **fixture screenshot gallery** at
`%TEMP%\moviedb-ui5-browser\review.html`. It is outside the application and has no
write controls. The same directory contains the 29 rendered snapshots, screenshots,
`fixtures.py`, browser scripts and `audit.json`, `regression.json`,
`company-recheck.json`, `final-check.json`. These are temporary review artifacts,
not committed product assets, and may be removed by OS temporary-file cleanup.

UI-5 ends here pending visual review. Do not start Stage 4E or submission work.
