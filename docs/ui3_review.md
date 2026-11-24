# UI-3 — movie discovery and profiles

Implemented on 12 November 2026, following visual approval of UI-2. Ready for
visual review. UI-4, UI-5 and Stage 4E have not been started.

## Page changes

- **Search:** prominent labelled search control, editorial heading, direct
  access to genre/date browsing, aligned compact results and distinct initial,
  empty and error states. Each result shows its title, exact TMDB ID, release
  date, rating and vote count. Mobile rows retain visible metadata labels.
- **Genre and dates:** grouped optional release window with inclusive/exclusive
  boundary explanations, responsive controls, reset link, result summary and
  the same result component as search.
- **Rankings:** clear Top Rated/Highest Revenue selection, visible qualification
  notes, numbered comparison tables, release information and exact TMDB IDs.
  Numeric values remain aligned, unrounded and free of assumed currency units.
- **Profiles:** title, original title and UTC release date lead into the tagline,
  overview and audience ratings. Supporting details, budget/revenue and
  production relationships follow. Mobile reading order puts ratings before
  supporting details. Source text, identifiers and parsing provenance remain
  available in the keyboard-operable disclosure. Missing, null and zero values
  retain their existing distinctions.

The existing UI-2 palette, typefaces, navigation and homepage remain unchanged.
No posters, data-derived images, new frameworks, additional frontend
dependencies or simulated loading states were introduced. Forms retain native
server navigation and validation.

## Files changed in UI-3

| File | Change |
| --- | --- |
| `app/templates/_discovery_ui.html` | New reusable page-heading and empty-state macros |
| `app/templates/movies.html` | Search layout and states |
| `app/templates/movie_filters.html` | Grouped filtering controls and states |
| `app/templates/_movie_results.html` | Shared aligned results and mobile metadata |
| `app/templates/rankings.html` | Ranking navigation and comparison tables |
| `app/templates/movie_profile.html` | Editorial profile composition |
| `app/templates/_profile_macros.html` | Production relationship presentation |
| `app/templates/profile_error.html` | Profile error layout with preserved return links |
| `app/static/app.css` | Scoped discovery/profile styling and breakpoints |
| `docs/project_status.md` | UI-3 review status and UI-2 approval |
| `docs/ui3_review.md` | This handoff |

Earlier uncommitted UI-2 changes remain in the working tree. No Python backend,
route behavior, query, data, deployment configuration, security control,
analytics script or CRUD implementation was changed by UI-3. No ETL, imports,
database writes, commits or pushes were performed.

## Verification

- All **122 existing application tests passed**, including exact query contracts,
  validation, order, result limits, escaping, large identifiers, precision,
  missing/null/zero values, UTC dates and profile return contexts.
- `git diff --check` passed.
- The standard launcher correctly refused to replace the existing port-5000
  listener. A fresh instance of the same application factory started on loopback
  port 5001 for review, without changing repository configuration.
- Compared the UI-2 instance and UI-3 instance using live read-only MySQL results:
  Inception search (7 rows), Action on 2010-07-15 (exclusive end 2010-07-16;
  2 rows), Top Rated (20 rows) and Highest Revenue (20 rows). Every ordered ID,
  title, profile URL and displayed data value matched. Search and filter form
  submission also preserved their existing parameter contracts.
- Followed a profile link and its return link for each of these four journeys.
  The existing unavailable-profile state retained the parameters and restored
  the exact ordered results.
- Live discovery pages fit 1440, 1024, 768, 390 and 320 pixel widths without
  horizontal page overflow. Desktop/mobile screenshots were inspected.
- Rendered **19 isolated fixture states** covering complete, long, absent,
  null and zero-valued profiles; duplicate titles; very long unbroken names;
  large integers and decimals; empty results; invalid inputs; unavailable
  services and missing profiles. These fit 1440, 768, 390 and 320 pixel widths.
  Refined profile layouts were checked again after the mobile reading-order
  and number-layout adjustments. No fixture data reached a live database.
- axe WCAG A/AA checks at desktop and mobile widths found no violations on the
  reviewed live discovery pages and all 19 fixture states. Browser JavaScript
  errors were absent. These are targeted checks, not an accessibility certification.
- Profile return-context active states, keyboard operation of source provenance,
  and the mobile menu's open/Escape/focus behavior passed.
- Homepage screenshots from the UI-2 and UI-3 instances were byte-identical at
  1440 and 390 pixels, including the shared navigation.

## Limitations

The live MongoDB-backed profile still returned the existing service-unavailable
response. Populated profile appearance and data handling were verified using
existing safe fixtures and extended in-memory cases instead. No database
infrastructure was changed to bypass this limitation. Demo activation was not
retried; CRUD and analytics redesign remain outside this stage.

No unresolved layout issues were found in the reviewed cases. Extremely long
values wrap while retaining their exact content. Bootstrap retains its existing
CDN dependency.

## Launch and review

The review instance uses <http://127.0.0.1:5001/movies?q=Inception> while it remains
running. For the normal launcher, stop your existing Flask instance first, then
run from the repository root:

```powershell
& '.\.venv\Scripts\python.exe' run_app.py
```

Open <http://127.0.0.1:5000/>. Restart Flask after template changes; a hard refresh
alone does not clear the server's template cache. Hard-refresh for CSS updates.

Review these routes at desktop and mobile widths:

- `/movies` and `/movies?q=Inception`
- `/movies/filter?genre_id=1&release_start=2010-07-15&release_end=2010-07-16`
- `/rankings?ranking=top-rated` and `/rankings?ranking=highest-revenue`
- A movie link from each list, followed by its Back link

Populated profiles require the existing MongoDB service to be available. Until
then, the fixture screenshots supplied with the handoff show the redesigned
profile. Stop after this review; subsequent UI stages require user approval.
