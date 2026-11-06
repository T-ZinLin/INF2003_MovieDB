# Stage 4A-3: MongoDB movie profiles

Completed 4 November 2026. Stage 4A is ready for completion and integration review.
Stage 4B has not started.

## Workflow and identity

Search at `/movies?q=Inception`, click a title, and return to the same search using
the profile's back link. Search still uses the unchanged Stage 2 MySQL query. Each
link carries the original `Movie.movie_id` as a decimal URL segment; the profile
route validates it and uses `bson.Int64` for `movies.find_one({'_id': ...})` in the
configured MongoDB database. Profiles perform no SQL query or relationship joins.
The `q` parameter only retains a bounded search prefix; it is not a return URL or
part of the MongoDB filter.

Accepted IDs are canonical positive ASCII integers from 1 to 9223372036854775807,
without leading zeros. Invalid IDs return a styled HTTP 400 before any database
access. A valid ID without a document returns 404; configuration/driver/query
failures return a sanitized 503. Raw exceptions and credentials are not displayed
or logged. Profile responses use `Cache-Control: no-store`; write methods are 405.

The lookup reuses the existing shared PyMongo client and automatic `_id` index.
It fetches one document with a two-second server execution cap inside a three-second
PyMongo operation deadline. No new index, client per request, collection creation,
shell process, ETL operation or cross-database synchronization is introduced.

## Presentation and data correctness

The responsive profile displays title/original title, tagline, overview, UTC release
date, runtime, status, original-language code, ratings/votes, popularity, finances,
genres and embedded companies/countries/spoken languages. Source metadata is in a
native expandable section, requiring no additional JavaScript. It includes IMDb
ID, document schema version, unsplit keywords, company parsing status/reason/source
row and the preserved raw association strings.

- Int64 identities stay exact; no ObjectId or JavaScript numeric conversion.
- Decimal128 values pass through `to_decimal()` and fixed-point formatting without
  binary floats or arithmetic. Integers retain every digit with display grouping.
  Stored decimal scale is retained: a native `0.0` need not look like MySQL's `0.000`.
- Stored null displays “Not available”; absent fields display “Not provided”.
  Valid zero remains zero. Missing finances never become synthetic zero amounts.
- Naive PyMongo datetimes represent UTC; aware values are converted to UTC before
  displaying their calendar date. Pre-1970 dates are supported.
- Runtime is labelled without assumed units, per the source contract. Financial
  amounts have no invented currency or profit/ROI calculation.
- Keywords remain one string. Raw association text retains whitespace and line
  breaks. Literal source strings such as `NA` and `null` are not reclassified.
- Only existing embedded associations are displayed. Empty company arrays mean
  no accepted associations, not proof that no company was involved. AMBIGUOUS
  parsing gets an explanatory notice and preserved provenance, without new links.
- Original-language codes stay separate from spoken-language labels. Jinja escapes
  dataset-derived text; formatters return ordinary strings, never trusted HTML.
- Posters, backdrop images and clickable source URLs are deferred. No image/API
  service, credentials or new dependency is required.

Driver references: [single-document reads](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/crud/query/find/)
and [BSON native types and UTC decoding](https://pymongo.readthedocs.io/en/stable/api/bson/index.html).

## Files

Added:

- `app/profiles.py`: validated BSON Int64 single-document repository function.
- `app/presentation.py`: exact-value and UTC-date template filters.
- `app/templates/movie_profile.html`, `_profile_macros.html`, `profile_error.html`:
  profile, reusable field/relationship display and friendly error states.
- `tests/test_app_profiles.py`: 16 focused BSON/profile tests.
- `docs/stage4a3_profiles.md`: this completion record.

Modified `app/__init__.py` (filter registration), `app/routes.py` (profile route),
`app/templates/movies.html` (title links), `base.html`, `index.html`,
`app/static/app.css`, `README.md`, `docs/project_status.md` and the historical note
in `docs/stage4a2_search.md`. Existing connection/configuration code, search query,
dependencies, SQL/MongoDB scripts and pre-existing handoff remain unchanged.

## Verification

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test_app*.py' -v
```

**42 tests passed:** the previous 26 foundation/search tests plus 16 profile tests.
They cover the search link/back navigation, exact Int64 filter including maximum
signed range, malformed/nonpositive/oversized IDs, complete/sparse profiles,
null/absent/zero values, 34-digit decimals and integers above JavaScript's exact
range, UTC/pre-1970 dates, unsplit keywords/raw whitespace, ambiguous companies,
HTML escaping, connection/query/timeouts, 404/503 responses, shared-client reuse,
absence of document mutation and write-method rejection. Fixtures are in memory;
no test documents were inserted and no historical test suite was run.

Limited live reads and HTTP/browser checks passed after the user restarted their
authenticated Flask process:

- MySQL search `Inception` returned seven linked results; selecting ID **27205**
  opened its MongoDB profile and retained the search on return.
- Inception showed **2010-07-15**, runtime **148**, rating **8.364**, **34,495** votes,
  budget **160,000,000**, revenue **825,532,764**, embedded metadata and SAFE provenance.
- **524087 (Dear Ex)** showed an empty accepted-company array, AMBIGUOUS status,
  original raw company text and source row **16,095**, with no invented company links.
- **1352799** exercised an existing sparse profile: missing values, native Decimal128
  **0.0**, and integer zero remained distinct. An initial verification assertion
  expecting MySQL's `0.000` display was corrected to the actual stored MongoDB scale;
  the presentation implementation did not require a numeric change.
- Invalid IDs returned **400**; the absent maximum signed ID returned **404**;
  POST to a profile returned **405**. Both `/health` probes passed.
- Desktop and 390px mobile layouts, expanded metadata, real search-link navigation
  and back navigation were inspected; no horizontal overflow was observed.

The final review removed an initially assumed runtime unit from the label, in
accordance with the approved model. All 42 tests passed again after that change.
The user restarted Flask again to load the final cached template.

No unresolved Stage 4A blocker remains. This is a limited integration check, not
a full-dataset audit or production deployment assessment. No database records,
schema objects, indexes, accounts or privileges were modified. No import, ETL,
CRUD, analytics, comparison page, new dependency, commit or push was performed.
No competing verification server was started. On a later continuation, Flask and
the manually started MongoDB process were stopped. The documented local MongoDB
instance was restarted without configuration changes; ping and live profile checks
passed again. Flask initially restarted without MYSQL_USER or MYSQL_PASSWORD, so
the user was asked to restore those environment variables securely in the launching
PowerShell window. Environment settings are captured at application creation;
`.env.example` is reference documentation, not an automatically loaded credential
file. After the user restored the variables and restarted Flask, the browser
workflow passed again: seven Inception search results, the original ID 27205
opening its final MongoDB profile, and the back link retaining the prefix.
`/health` returned HTTP 200 with both MySQL SELECT 1 and MongoDB ping verified.
