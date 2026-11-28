# TMDB cleaning and ETL preparation

The ETL reads the original `TMDB_movie_dataset_v11.csv` from the project root and writes cleaned CSVs and audit records for the two database loaders. It runs entirely on local files. The source submission ZIP already includes the prepared inputs in `data/processed/` and the audit records in `data/audit/`.

The [inspection report](data/inspection/dataset_inspection_report.md), [column profile](data/inspection/column_profile.csv), and [1,000-row sample](data/inspection/tmdb_sample_1000.csv) describe the raw snapshot before cleaning.

## Run

To reproduce the ETL, open PowerShell in the folder containing `run_app.py` and the full input CSV. The pipeline uses Python’s standard library and works with Python 3.10 or newer. The commands below use the project’s verified Python 3.12 version. Python’s CSV reader preserves literal `NA`, `na`, `None`, `Nan`, and `null` strings.

```powershell
py -3.12 src/etl/clean_tmdb.py --help
py -3.12 -m unittest discover -s tests -p "test_etl.py" -v
```

When preparing a fresh copy of the database inputs, run:

```powershell
py -3.12 src/etl/clean_tmdb.py
```

By default the script reads the full CSV from the project root, uses a chunk size of 25,000, and writes to `data/`. Use `--input`, `--output-dir`, `--chunk-size`, or `--as-of` for an explicit run. When repeating a published snapshot, preserve its `audit/lookup_id_registry.json` in the output directory so label IDs stay stable.

The fixed default review date is **2026-09-23**, rather than the moving system date. Change `--as-of` deliberately for a different date-based review. Records dated after that date are flagged, retained, and never inferred to be invalid solely because they are future releases.

## Files

```text
TMDB_movie_dataset_v11.csv           original source, left in place
data/
  inspection/                       original profile, sample and inspection report
  raw/README.md                     explains the original source location
  processed/
    movies.csv
    genres.csv
    movie_genres.csv
    production_companies.csv
    movie_companies.csv
    countries.csv
    movie_countries.csv
    languages.csv
    movie_languages.csv
    movie_nosql_source.csv
  audit/
    etl_summary.md
    etl_summary.json
    rejected_movies.csv
    duplicate_resolution.csv
    company_parsing_review.csv
    company_parsing_heuristic.csv
    company_parsing_audit.csv
    validation_issues.csv
    lookup_id_registry.json
src/etl/
  clean_tmdb.py                      orchestration, streaming writes, integrity checks
  parsers.py                         label and conservative company parsers
  validators.py                      scalar cleaning, scoring, review flags
tests/test_etl.py                    boundary and end-to-end tests
```

`movies.csv` contains exactly these columns:

```text
movie_id,title,original_title,release_date,runtime,overview,tagline,status,adult,budget,revenue,popularity,vote_average,vote_count,original_language,imdb_id,homepage,poster_path,backdrop_path
```

Lookups have an integer ID and `name`. ID columns are `genre_id`, `company_id`, `country_id`, and `language_id`. Junction files have `movie_id` and the corresponding lookup ID. No keyword lookup/junction is generated.

`movie_nosql_source.csv` has `movie_id,title,overview,genres_raw,genres_clean_json,production_companies_raw,production_countries_raw,spoken_languages_raw,keywords`. It includes exactly the retained movies. Raw fields retain the selected source record's **exact decoded text**, including any outer whitespace. The `keywords` field receives **outer whitespace cleanup only** and is never split; `genres_clean_json` is a JSON array of cleaned genre labels. Original raw keywords remain recoverable from the unchanged source; duplicate winner provenance is in the audit.

CSV has no native date/boolean/null types. Outputs serialize valid dates as `YYYY-MM-DD`, booleans as `True`/`False`, and nulls as empty fields. Python integers retain values above 32-bit range; `Decimal` preserves fractional scores without binary float rounding. Later loaders must assign explicit types (including a sufficiently wide integer for revenue), distinguish null from zero, and **disable default NA-string inference**. With pandas, start with `dtype=str, keep_default_na=False` and explicitly map empty fields. Literal null-like tokens in numeric/date/boolean fields still undergo the explicitly documented type validation; invalid values remain available in validation audit `raw_value` rather than being silently discarded.

## Deterministic duplicate resolution

1. Group by positive integer movie ID. Canonical integer parsing also joins differently formatted representations of the same integer; invalid IDs are rejected and audited.
2. Score all **23 fields excluding id** with equal weight: 1 for a usable nonempty scalar or a nonempty list field, 0 otherwise. Lists score once regardless of label count. Budget/revenue/runtime zeros and invalid scalar values score 0. Boolean `False` and valid vote/rating/popularity zeros count as populated. Literal null-like text counts as text. This is a documented completeness heuristic, not a truth or freshness score.
3. Prefer the highest score, then higher valid `vote_count`, then higher valid `popularity` (missing/invalid tie-break values rank below valid zero).
4. Choose the **earliest source data row** for a remaining tie. Source row numbers are 1-based logical CSV records excluding the header, not physical lines. This **does not mean newer data**.
5. Identical rows therefore retain one copy. Conflicting winners are selected as complete rows: values from competing records are never combined.
6. Apply the missing-title rejection rule to the selected record. A lower-ranked duplicate is not substituted silently if the winner has an unusable title.

`duplicate_resolution.csv` has one row per duplicated ID, occurrences, differing raw columns, selected source row, deciding rule, winning score/tie-break values, all candidate scores/source rows, and the differing raw values. Identical duplicate extras are counted separately as a subset of all duplicate records resolved. Losing duplicate records are not separately included in the scalar validation report.

## Cleaning and validation rules

| Field | Rule |
| --- | --- |
| Normal text | Trim outer whitespace; empty/whitespace-only becomes null. Preserve literal NA/None/null-like text and internal whitespace. No encoding repair. |
| Title | Selected rows with an empty/whitespace-only title go to rejected_movies.csv. Suspicious/spam-like titles remain and are flagged. |
| Budget, revenue | Zero → null; negative → null plus flag; positive integer → keep. |
| Runtime | Zero → null; negative → null plus flag; positive integer → keep, even if extreme. |
| Vote average | Keep 0–10 inclusive. Invalid, nonfinite, negative, or >10 → null plus flag. Zero remains zero. |
| Vote count | Keep nonnegative integers, including zero; invalid/negative/fractional → null plus flag. |
| Popularity | Keep nonnegative finite decimal values, including zero and values above 100; invalid/negative → null plus flag. |
| Release date | Require a real calendar date in YYYY-MM-DD. Empty → null; malformed → null plus flag. Valid old/future dates are retained. |
| Adult | Map exact True/False after outer whitespace cleanup. Empty → null; unexpected text → null plus flag; movie retained. |
| Genres/countries/spoken languages | Split only on comma+space, trim token edges, omit empty fragments, remove repeated exact-case labels within the movie. |
| Keywords | Preserve after outer whitespace cleanup. Never split, normalize into SQL tables, or reconstruct boundaries. |

The unlabeled numeric rules in the task are interpreted in their listed order as budget, revenue, runtime, vote_average, vote_count, popularity. Missing/invalid scalar values do not reject an otherwise usable movie. Only invalid identity or unusable title triggers rejection.

Review thresholds are heuristics, not deletion rules:

- Runtime >600; budget >500,000,000; revenue >3,000,000,000. Financial currency and runtime units are not asserted by the CSV itself. No conversion is performed.
- Release date before 1888-01-01 or after the fixed review date.
- More than 10 distinct country labels or more than 1,000 raw country characters.
- Service/spam title phrases: `car rental…customer/service` or `customer…service…phone/number`. This is deliberately a limited heuristic, not an exhaustive spam detector.
- Unicode replacement characters, selected mojibake patterns, and control characters. Text is preserved, never repaired.
- Positive rating with zero votes, or zero rating with positive votes. Both fields are preserved if individually valid.

`validation_issues.csv` contains `movie_id,source_row,field,issue_code,raw_value,details`. Counts refer to issue rows, not distinct movies. `rejected_movies.csv` preserves the complete raw rejected record with `source_row` and `rejection_reason`.

## Label identities and stable IDs

Genres, countries and spoken languages are normalized by **exact-case labels**, not external identities. Country names are not verified ISO entities; unusual/historical labels remain. Names such as `Chichewa; Nyanja` and `Haitian; Haitian Creole` retain semicolons. The original-language code remains separately in `movies.csv`; no code/name correspondence is invented.

On the first run, each lookup's names are sorted by Unicode code-point order and assigned positive integer IDs. `data/audit/lookup_id_registry.json` persists these assignments. Later runs reuse IDs, assign sorted newly discovered names IDs above the previous maximum, and reserve IDs for labels no longer present. Active lookup CSVs include only labels used in the current output. Retain the registry when exchanging datasets or updating the source. Starting without a registry gives deterministic IDs for the same vocabulary but cannot promise the same IDs after vocabulary changes. Casing differences are not merged.

## Company parsing confidence and provenance

Every nonempty company field on a retained, selected movie is classified deterministically. Empty/whitespace-only fields have no status and generate no links. These classifications assess observed boundary syntax, not independently verified company identity.

| Status | Rules | Normalized company links |
| --- | --- | --- |
| SAFE | Single name or ordinary comma-space list with no evidence of embedded name commas. Pipes and semicolons remain literal characters, not separators. | Included; no manual review |
| HEURISTIC | Reattach whole corporate suffix fragments; preserve commas inside balanced parentheses/brackets/double quotes; remove repeated exact-case labels. | Included; separate heuristic audit |
| AMBIGUOUS | Trailing/empty delimiters, unresolved top-level commas without spaces, unbalanced enclosures, orphan suffixes, uncertain suffix chains, or obviously suspicious standalone punctuation/conjunction fragments. | Entire field excluded; manual review |

Examples:

- `Legendary Pictures, Syncopy, Warner Bros. Pictures` → three labels, **SAFE**.
- `Lawrence Turman Films, Inc., AVCO Embassy Pictures` → `Lawrence Turman Films, Inc.` and `AVCO Embassy Pictures`, **HEURISTIC**.
- `Henson Associates, Inc., Lucasfilm Ltd., The Jim Henson Company` → three labels with `Inc.` attached, **HEURISTIC**.
- `ONF | NFB` → one unchanged label, **SAFE**.
- `Company, Ltd.` → one label, **HEURISTIC**.

Suffix matching is case-insensitive only to recognize the repair rule; original case is preserved. Whole-fragment variants include `Inc.`, `Inc`, `Ltd.`, `Ltd`, `LLC`, `L.L.C.`, `Co.`, `Corp.`, `Corporation`, `Limited`, and the other explicit forms in parsers.py. A known `Co., Ltd.`/`Co., Limited` chain can be reassembled, while combinations such as `Inc., LLC` remain ambiguous. Suffix-like text inside an otherwise complete company name is not separated. Unresolved commas without spaces stay in the audit candidate rather than being guessed apart. Enclosed commas, including commas without spaces, are preserved within their group. A malformed field takes AMBIGUOUS priority even if part of it can be repaired.

Names retain exact case; `Company` and `company` remain different labels. Exact repeated labels within one movie are removed. Existing lookup IDs remain reserved in the persistent registry; only names used by current SAFE/HEURISTIC links appear in the active production_companies.csv.

All three company audit files share `movie_id,source_row,raw_company_string,parsed_companies,parse_status,parse_reason`. `parsed_companies` is a JSON array. Raw strings are preserved exactly, including outer whitespace.

- `company_parsing_audit.csv`: every nonempty retained company field, including SAFE results.
- `company_parsing_heuristic.csv`: HEURISTIC records only; these are not manual-review flags.
- `company_parsing_review.csv`: AMBIGUOUS records only. Candidate names are evidence, not invented lookup identities.

Only AMBIGUOUS company parsing adds a `company_parsing_review` entry to validation_issues.csv. Existing encoding/other data-quality flags are independent of parsing confidence. Every selected raw field also remains in movie_nosql_source.csv, including ambiguous fields with no normalized links. Excluded-link counts mean **distinct provisional candidate labels withheld from ambiguous rows**, not the unknowable true number of source company entities. No partial links are retained from an ambiguous field.

The pipeline re-parses saved provenance, checks that heuristic/review files are exact status subsets, and checks every emitted company link against the SAFE/HEURISTIC audit records. Status counts cover retained movies after duplicate selection/title rejection, not discarded duplicate source rows. No external entity matching or case-based company merging is performed.

## Execution and integrity

The pipeline reads the CSV twice in 25,000-record batches. Pass 1 stores compact winning-row metadata by movie ID; pass 2 emits selected rows, audits, and temporary label links. It holds neither the full input DataFrame nor the full input text in memory. Exact duplicate comparison retains raw rows only for repeated IDs. Lookups and final key validation use sets; memory grows with unique IDs/labels/links and is not constant. Temporary disk space is required for staged CSVs and provisional link files.

After writing, the pipeline independently re-reads outputs and verifies:

- Unique positive movie IDs and usable titles.
- Unique lookup IDs/names and junction composite pairs.
- Every junction's movie and lookup foreign keys exist.
- Movie/NoSQL source ID sets agree exactly.
- Raw count minus duplicate extras minus rejected records equals final movies.
- Original input SHA-256 is unchanged.

Outputs are staged inside `data/.etl-stage-*` and published only after validation. Each file replacement is atomic, but the multi-file set is not a database transaction. Do not consume outputs while a run is active. The `.etl.lock` prevents concurrent runs. If the process is forcibly interrupted, check that no ETL process remains before manually removing its stale lock, and rerun the pipeline to regenerate a complete matching set. A source/schema/read/validation failure aborts rather than skipping malformed records. Existing outputs are untouched until validation succeeds; a filesystem interruption during publication requires a rerun.

The test fixture covers all duplicate tie-breaks, repeatability across chunk sizes, source preservation, ID stability after adding a label, financial bounds, literal null-like strings, future/old dates, malformed booleans, company ambiguity, rejection, and detection of an orphan junction reference. Audit summaries provide the actual full-dataset results.

The ETL stops at these CSVs and audits. Company identity, historical/ambiguous country/language labels, financial missingness, spam and extreme/encoding anomalies retain the limitations documented above. The separate [relational schema](docs/relational_schema.md) is deployed on MySQL 8.4.13 with **5,544,613 imported rows**. Stage 2 search, five analytical views and index optimisation are complete. The [import results](docs/stage1cb_import_results.json) record the verified row counts. Do not rerun ETL, creation or import against the completed deployment.
