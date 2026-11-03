# MongoDB document model — Stage 3A

**Status: proposed design, 2 November 2026; implementation awaits review.**
This follows the approved architecture recorded in [project status](project_status.md),
the [ETL contract](../README_ETL.md), [relational schema](relational_schema.md),
and existing Stage 2 queries/views. Only small movie/source samples and relevant
lookup/junction/audit records were inspected; numeric limits below reuse the
existing [datatype review](datatype_review.json). The original proposal and Week 10
slides were not present in the repository; conceptual alignment uses the requirements
specified for this stage, without claiming a direct review of those materials.

## 1. Recommended collection and access patterns

Use **one `movies` collection**, with one document per retained TMDB movie
(expected initial count: **1,499,494**). A movie profile needs its attributes,
genres, companies, production countries, spoken languages and source text together.
Embed these small related structures so a profile is retrieved by one identity;
list pages can project only the title, date, ratings and image path.

Set `_id` to the original `movies.csv.movie_id`, explicitly encoded as BSON
**Int64**. Do not generate an ObjectId or duplicate this identity in a second
`movie_id` field. Titles and IMDb IDs are not unique keys. Reject duplicate input
IDs rather than selecting another winner; ETL already made that decision.
Preserve lookup IDs as project label identities, including their existing gaps.

No separate genre/company/country/language collections are needed for this workload.
Embedded IDs support SQL comparisons and future maintenance; they are not MongoDB
foreign keys. A separate company collection would have a genuine future purpose
if independently maintained, verified company profiles or unlinked companies
become application requirements. Current data contains labels and parse provenance,
not headquarters, logos or official TMDB company identities. Keep audit files
external rather than creating an audit collection solely to demonstrate NoSQL.

## 2. Representative document from processed data

The following is a **design illustration in Extended JSON notation**, not an
import script. Values come from retained movie **27205 (Inception)**, its junctions,
lookups and company audit row. Association arrays are sorted by existing lookup ID
for deterministic construction; this order is not a ranking or billing order.

```json
{
  "_id": {"$numberLong": "27205"},
  "schema_version": {"$numberInt": "1"},
  "title": "Inception",
  "original_title": "Inception",
  "release_date": {"$date": "2010-07-15T00:00:00.000Z"},
  "runtime": {"$numberInt": "148"},
  "overview": "Cobb, a skilled thief who commits corporate espionage by infiltrating the subconscious of his targets is offered a chance to regain his old life as payment for a task considered to be impossible: \"inception\", the implantation of another person's idea into a target's subconscious.",
  "tagline": "Your mind is the scene of the crime.",
  "status": "Released",
  "adult": false,
  "original_language": "en",
  "ratings": {
    "vote_average": {"$numberDecimal": "8.364"},
    "vote_count": {"$numberInt": "34495"}
  },
  "popularity": {"$numberDecimal": "83.952"},
  "financials": {
    "budget": {"$numberLong": "160000000"},
    "revenue": {"$numberLong": "825532764"}
  },
  "genres": [
    {"genre_id": {"$numberInt": "1"}, "name": "Action"},
    {"genre_id": {"$numberInt": "2"}, "name": "Adventure"},
    {"genre_id": {"$numberInt": "15"}, "name": "Science Fiction"}
  ],
  "production_companies": [
    {"company_id": {"$numberInt": "97322"}, "name": "Legendary Pictures"},
    {"company_id": {"$numberInt": "164407"}, "name": "Syncopy"},
    {"company_id": {"$numberInt": "184374"}, "name": "Warner Bros. Pictures"}
  ],
  "production_countries": [
    {"country_id": {"$numberInt": "236"}, "name": "United Kingdom"},
    {"country_id": {"$numberInt": "238"}, "name": "United States of America"}
  ],
  "spoken_languages": [
    {"language_id": {"$numberInt": "40"}, "name": "English"},
    {"language_id": {"$numberInt": "47"}, "name": "French"},
    {"language_id": {"$numberInt": "75"}, "name": "Japanese"},
    {"language_id": {"$numberInt": "153"}, "name": "Swahili"}
  ],
  "imdb_id": "tt1375666",
  "homepage": "https://www.warnerbros.com/movies/inception",
  "poster_path": "/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg",
  "backdrop_path": "/8ZTVqvKDQ8emSGUEMjsS4yHAwrp.jpg",
  "keywords": {
    "source_text": "rescue, mission, dream, airplane, paris, france, virtual reality, kidnapping, philosophy, spy, allegory, manipulation, car crash, heist, memory, architecture, los angeles, california, dream world, subconscious"
  },
  "source": {
    "genres_raw": "Action, Science Fiction, Adventure",
    "production_companies_raw": "Legendary Pictures, Syncopy, Warner Bros. Pictures",
    "production_countries_raw": "United Kingdom, United States of America",
    "spoken_languages_raw": "English, French, Japanese, Swahili",
    "company_parse": {
      "status": "SAFE",
      "reason": "normal_comma_space_list",
      "source_row": {"$numberLong": "1"}
    }
  }
}
```

## 3. Field types, mappings and missing values

Below, **M** = `data/processed/movies.csv`, **N** =
`data/processed/movie_nosql_source.csv`, **A** =
`data/audit/company_parsing_audit.csv`. Join by canonical integer `movie_id`,
never by title or row position. Nested containers are BSON documents; each listed
association is a BSON array of documents.

| Document field | BSON type | Source / rule |
| --- | --- | --- |
| `_id` | Int64, required | M.movie_id; positive original TMDB identity |
| `schema_version` | Int32, required | Loader constant `1`; document layout version, not ETL rerun |
| `title` | String, required | M.title; retain cleaned spelling/case |
| `original_title`, `overview`, `tagline`, `status` | String or null | Same-named M fields |
| `release_date` | Date or null | M.release_date; calendar date encoded at midnight UTC |
| `runtime` | Int32 or null | M.runtime; no new unit assertion or outlier cap |
| `adult` | Boolean or null | M.adult: exact `True` / `False` conversion |
| `original_language` | String or null | M.original_language; source code, not a spoken-language ID |
| `ratings.vote_average` | Decimal128 or null | M.vote_average, exact decimal conversion |
| `ratings.vote_count` | Int32 or null | M.vote_count; valid zero retained |
| `popularity` | Decimal128 or null | M.popularity, exact decimal conversion; not a percentage |
| `financials.budget`, `financials.revenue` | Int64 or null | M.budget / M.revenue; integer amounts, no currency inferred |
| `imdb_id`, `homepage`, `poster_path`, `backdrop_path` | String or null | Same-named M fields; no generated URLs |
| `genres[]` | `{genre_id: Int32, name: String}` | `movie_genres.csv` joined to `genres.csv` by genre_id |
| `production_companies[]` | `{company_id: Int32, name: String}` | `movie_companies.csv` joined to `production_companies.csv` by company_id |
| `production_countries[]` | `{country_id: Int32, name: String}` | `movie_countries.csv` joined to `countries.csv` by country_id |
| `spoken_languages[]` | `{language_id: Int32, name: String}` | `movie_languages.csv` joined to `languages.csv` by language_id |
| `keywords.source_text` | String, when present | N.keywords, already outer-trimmed by ETL; not fully raw original text |
| `source.genres_raw`, `source.production_companies_raw`, `source.production_countries_raw`, `source.spoken_languages_raw` | String, always present | Same-named N fields; preserve exact decoded text, including whitespace and empty strings |
| `source.company_parse.status`, `.reason` | String, when audit exists | A.parse_status / A.parse_reason, copied without reclassification |
| `source.company_parse.source_row` | Int64, when audit exists | A.source_row; original logical CSV record, not physical line or processed row |

N.title and N.overview are consistency checks against M, not competing values to
merge. Compare N.genres_clean_json's decoded label set with the joined genre set;
do not store the JSON string or a second cleaned genre array. Compare
A.raw_company_string with N.production_companies_raw and check accepted audit
labels against existing company links. Keep full audit candidates external.

**Missingness:** all M-derived scalar fields and the `ratings`/`financials`
containers are present; empty scalar CSV cells become BSON null. Association
arrays are always present and empty when there are no accepted links. Omit
`keywords` when N.keywords is empty and `source.company_parse` when there is no
audit because the raw company field is empty/whitespace-only. Nonempty company
text without its audit is an input inconsistency, not permission to guess a status.
Future optional enrichment may be absent; existing fields must retain their types.
Literal text `NA`, `None`, `null`, etc. remains text; disable automatic NA inference.

**Precision and dates:** construct Decimal128 directly from CSV decimal strings,
never binary floats. Its 34 significant digits cover the reviewed popularity and
rating precision (including popularity `0.1928571428571428`). Int64 exactly stores
current integer finances, including revenue `4,999,999,999`. BSON integers are
signed, unlike the SQL unsigned columns: preflight every ID/count/amount against
the chosen width and fail on overflow rather than truncate or change type silently.
Financial/runtime nulls stay null; valid score/count zeros stay zero. BSON Date
represents a UTC instant, so use UTC consistently for display, ranges and year
extraction to preserve the original date, including pre-1970/future dates; do not
use BSON Timestamp. See [MongoDB BSON types](https://www.mongodb.com/docs/manual/reference/bson-types/).

## 4. Keywords and company ambiguity

Keywords remain **one preserved string**, even when comma-separated fragments
appear plausible. Text matching may find words or substrings, but cannot establish
keyword membership or reliable keyword-frequency counts. A future verified keyword
array would require explicit boundary evidence and provenance while retaining
`source_text`; it is not part of this load.

Only existing SAFE/HEURISTIC junction links populate `production_companies`.
AMBIGUOUS records have `production_companies: []` and retain exact raw text plus
status/reason. An empty array therefore means **no accepted associations**, not
proof that a movie had no production company. For example, audit movie **524087**
has status `AMBIGUOUS`, reason `unresolved_comma_without_space`, and raw text
`Dear Studio Production, Warner Bros. Pictures, MediaLink Entertainment, Comic Communication Co. ,Ltd`.
Do not promote any candidate from this field into a company link, even an apparently
recognisable name. No re-parsing or case-based entity merging is permitted.

Production-country labels are not company headquarters or verified ISO entities.
Spoken-language names (including semicolons within labels) remain separate from
the original-language code. No inferred code/name mapping is added.

## 5. Search, analytics and SQL comparison contract

| Access pattern | Proposed use of the document |
| --- | --- |
| Movie detail | Exact Int64 `_id` lookup; return embedded metadata and optional text |
| Title browse | Literal exact/prefix title matching with bounded results; escape regex metacharacters if regex is used |
| Genre/date filtering | Match genre ID and half-open UTC date interval; preserve Stage 2 date-descending, ID-descending order |
| Ranking | Ratings with minimum votes; popularity; known positive revenue. Match SQL thresholds and tie-breaks: rating/votes descending then ID ascending; revenue then ID descending |
| Company/country/language browse | Filter embedded IDs; show preserved names and company confidence where relevant |
| Genre/year and company analytics | Group accepted associations with movie dates, popularity and eligible ratings |
| Financial/year analytics | Known/missing populations, reported amounts and positive-pair difference/ROI |
| Source exploration | Overview/keyword-text matching and ambiguous-company review, without inventing keyword entities |

Keep lookup matching case-sensitive using IDs or simple binary name comparison;
do not set a case-insensitive default for the whole collection. Title search needs
an explicit policy: a case-insensitive prefix regex is a functional starting point,
but does not reproduce every `utf8mb4_unicode_ci` accent/Unicode/sort rule. A
case-insensitive index does not accelerate regex through collation. Agree a shared
comparison corpus and ordering before claiming SQL-equivalent title results or
timings; consider a documented derived search key only if later performance work
justifies it. [MongoDB regex behavior](https://www.mongodb.com/docs/manual/reference/operator/query/regex/).

Future pipelines should expand **one association array per analysis**, not multiply
genres by companies by languages. Count each movie once per label, group by stable
IDs and preserve exact names. Multi-label group counts are not additive distinct
movie totals. Keep unknown release dates in a null-year group. Match Stage 2's
unweighted rating averages for movies with at least 100 votes, contributing counts,
and company first/latest *movie release* dates. Empty arrays contribute no label group.
Current lookup CSVs contain only used labels; this collection cannot independently
report zero-movie lookup rows if future CRUD leaves unused labels in MySQL.

For finances, retain independent known-value counts and separate positive-pair
counts/totals; derive differences and the mean per-movie ROI only from positive
budget/revenue pairs. Convert amounts to Decimal128 before sums, means and division
to avoid floating-point arithmetic. Explicitly return null for aggregates with
zero contributing values: MongoDB `$sum` can otherwise return zero where SQL SUM
returns NULL. Compare calculated decimals at an agreed output scale because division
precision differs across engines. Do not persist release year, profit or ROI, or
describe revenue minus budget as accounting profit. [MongoDB sum semantics](https://www.mongodb.com/docs/manual/reference/operator/aggregation/sum/).

Index selection and pipelines are deferred. Candidates follow measured workloads:
title search, genre/date, rating/vote/ID ordering and revenue/ID ordering. Array
indexes are multikey; do not propose a compound index spanning independent arrays
such as genres and companies. [Multikey index rules](https://www.mongodb.com/docs/manual/core/indexes/index-types/index-multikey/).

## 6. Embedding trade-offs and Week 10 concepts

- **Document-oriented BSON:** the movie is the retrieval/update unit, with typed
  dates, decimals and identity instead of nine table-shaped collections.
- **Nested documents and arrays:** ratings/finances group related scalars;
  association arrays denormalise IDs and display names for profile reads without
  runtime lookup joins. A single-document update can be atomic; broad analytical
  scans are not automatically faster than SQL joins.
- **Flexible schema:** optional keyword/provenance sections and later justified
  enrichment can vary by movie. Flexibility does not remove validation: enforce
  required identity/title, type/null rules and per-movie distinct association IDs
  in the future loader and an appropriate collection validator.
- **Duplication and size:** repeated label names and raw/clean representations
  cost storage and write work in exchange for simple reads and preserved evidence.
  Arrays are limited to source associations; no growing review/event histories or
  media binaries are embedded. Check actual encoded BSON sizes during loading;
  samples alone do not prove all documents fit the **16 MiB** limit. Fail and
  review any oversized document rather than truncate data. See [embedding and
  document limits](https://www.mongodb.com/docs/manual/data-modeling/embedding/).
- **Consistency:** MySQL retains FK/unique/check enforcement and central lookup
  labels. MongoDB will not enforce cross-document label identity or synchronise
  MySQL automatically. Label corrections require coordinated updates to every
  embedded copy; changing spelling can also change the ETL's exact-label identity,
  so preserve registry policy rather than silently merging labels.

Initially both databases represent the same frozen processed snapshot; no live
dual-write mechanism is proposed. Before future CRUD, designate one authoritative
write path (recommended: MySQL for shared structured fields, MongoDB for genuinely
Mongo-only content). Apply shared changes through an idempotent, retryable projection
keyed by TMDB ID, including deletes and reconciliation; expose synchronisation
failures rather than reporting both writes successful. Cross-database changes are
not one atomic transaction. Regeneration must preserve separately owned Mongo-only
fields, and partial updates must respect source/provenance ownership. This future
work is outside Stage 3B's initial snapshot load.

## 7. Brief Stage 3B implementation plan and readiness

1. After design review, choose the MongoDB deployment/version and compatible driver;
   install/configure a separate target database. Leave the completed MySQL deployment
   and ETL untouched.
2. Read a consistent set of existing processed CSVs and company audit; record input
   fingerprints in an external load manifest. Validate ID-set equality, duplicate
   IDs/pairs, lookup resolution, audit/link agreement, numeric widths and exact
   conversions. Do not rerun ETL or read raw data to choose replacement winners.
3. Implement bounded-memory assembly with keyed staging/streaming as needed for
   1.5 million movies; do not assume CSV row positions align or materialise the whole
   dataset in RAM. Create the collection with the agreed validation rules and load
   explicit typed documents in batches, with a deliberate retry/resume policy keyed
   by `_id`. Publish the snapshot for use only after full validation.
4. Verify expected count and complete ID agreement, BSON types, null/decimal/date
   fidelity, association counts and representative SAFE/HEURISTIC/AMBIGUOUS cases.
   Compare logical values to the processed snapshot and SQL baseline. Plan workload
   indexes and subsequent search/aggregation implementation as separately reviewed
   follow-on work; none are created here.

**Readiness:** Stage 3B can proceed after review of this design. Deployment/driver
selection and exact cross-engine title-search semantics remain implementation
decisions; neither requires re-cleaning the data. Direct cross-checking against the
original proposal/lecture slides remains possible if those materials are supplied.
Stage 3A creates only this document: no installation, collections, indexes, loader,
imports, pipelines or changes to existing SQL/ETL/processed datasets.
