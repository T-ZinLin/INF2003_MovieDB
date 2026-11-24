# UI-2 — global theme, navigation and homepage

Implemented on 12 November 2026. Ready for visual review; UI-3, UI-4, UI-5 and
Stage 4E have not been started.

## Visual changes

- Shared Cinematic Editorial palette: charcoal canvas, warm cream text,
  burgundy actions, muted supporting text and restrained borders.
- Local Georgia serif headings and Segoe UI body text, with fallbacks; no new
  font service or frontend dependency.
- MovieDB identity and six navigation destinations, with active page/section
  states. Profiles retain the relevant discovery section's active state.
- Mobile menu supports Enter/Space, Escape and focus restoration. Without
  JavaScript, all navigation links remain visible. A skip link and visible
  keyboard focus styles are retained.
- Editorial homepage with discovery and analytics actions, an original local
  decorative SVG reel, numbered discovery links, a research feature and a demo
  workspace entry. No posters, image API, invented statistics or remote artwork.
- Reusable styling for controls, tables, panels, notices and existing page
  layouts. Chart colors follow the theme, with cream labels, burgundy bars and
  a contrasting tan financial series. All chart data and calculations remain
  unchanged.

## Files

| File | Purpose |
| --- | --- |
| `app/templates/base.html` | Shared identity, navigation, active states and page shell |
| `app/templates/index.html` | Editorial homepage and entry points |
| `app/static/app.css` | Shared tokens, component styles and responsive layouts |
| `app/static/navigation.js` | Progressive mobile menu enhancement |
| `app/static/film-reel.svg` | Original decorative homepage illustration |
| `app/static/analytics_counts.js` | Chart presentation colors only |
| `docs/project_status.md` | UI-2 review status |
| `docs/ui2_review.md` | This handoff |

No Flask routes, queries, schemas, credentials, database infrastructure, CRUD
logic or security controls were changed. No imports, ETL, commits or pushes
were performed.

## Verification

- `python -m unittest discover -s tests -p 'test_app*.py'`: **122 passed**.
- JavaScript syntax checks and `git diff --check`: passed.
- The standard Flask launcher starts successfully at `127.0.0.1:5000`.
- Headless Microsoft Edge: homepage checked at 320, 390, 768, 991, 992, 1024
  and 1440 pixels. A tablet-width illustration overflow was found and fixed.
- Live search, empty search, genre/date filtering, both rankings, all five
  analytics forms, analytics directory, demo-disabled notice, health page and
  invalid/unavailable profile states were checked at desktop and mobile widths.
- Explicitly submitted the live Action report for 2019 (exclusive end 2020):
  1,497 releases. The chart and table render at 1440, 390 and 320 pixels.
  Canvas sizing is bounded while Chart.js responds to viewport changes.
- Isolated existing test fixtures rendered populated search, rankings, profiles,
  genre analytics and demo list/create/edit/delete/detail pages. No fixture was
  written to a real database. All fit 1440, 390 and 320 pixel viewports.
- Profile navigation correctly highlights search, filter or rankings according
  to the validated return context. Mobile menu keyboard operation, Escape,
  focus restoration and navigation without JavaScript passed.
- Automated axe WCAG A/AA checks found no violations on the homepage and the
  populated fixture pages, or the live mobile genre report. This is a targeted
  automated check, not a full accessibility certification.
- Fixture chart counts remained `[3, 2]`. Blocking Chart.js preserved the
  explanatory fallback and exact HTML table. No browser JavaScript errors were
  observed during the reviewed journeys.

## Local limitations and review

MySQL read-only workflows worked. The MongoDB-backed live profile returned its
existing service-unavailable state. The `--demo` launcher refused activation
with its existing targets/identities/grants/provisioning check, so live CRUD was
not exercised. Populated profiles and CRUD styling were reviewed using isolated
fixtures instead. No backend configuration was changed to bypass these checks.

Bootstrap retains its existing CDN dependency. Other pages retain their current
structures with the shared theme; their full redesign remains deferred.

From the repository root:

```powershell
& '.\.venv\Scripts\python.exe' run_app.py
```

Open <http://127.0.0.1:5000/>. If an instance is already listening, reuse it; the
launcher will not replace an existing listener. Hard-refresh after CSS changes.
Review the homepage, its links and the mobile menu first, then the discovery
and analytics pages. Demo movies retains the disabled notice under normal
startup. The existing `--demo` option requires the previously provisioned
services to pass activation checks.
