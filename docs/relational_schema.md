# Relational schema: Movie Industry Intelligence Platform

This schema maps the completed ETL's nine SQL-oriented CSVs to nine relational tables. Keywords remain outside SQL. **Current status, 31 October 2026: MySQL 8.4.13 contains 5,544,613 rows across nine base tables, five analytical views and 25 physical indexes.** Stage 2C's retained rating index is included in `sql/schema.sql`. See [project status](project_status.md), [historical deployment evidence](stage1b_live_deployment.md) and [completed import](database_import.md).

## Files and execution status

- `sql/schema.sql`: nine `CREATE TABLE` statements, with indexes and constraints.
- `sql/schema_validation.sql`: 30 read-only statements for inspecting tables, columns, keys, constraints, indexes and server settings after creation.
- `tests/test_schema.py`: static schema-contract checks, including rating-index direction and the 25-index total.
- `sql/create_database.sql`, `sql/import_data.sql`, `sql/post_import_validation.sql`: completed deployment/import workflow; do not rerun against the populated database.
- `sql/views/analytics_views.sql` and `sql/queries/`: five reusable views, four search queries and five analytical examples.
- `docs/datatype_review.json`: measured numeric ranges, precision, NULL counts, table counts and SHA-256 fingerprints of the current processed files.

Validation performed on 23 September 2026:

- No MySQL/MariaDB executable on PATH, matching Windows service/process, server in the checked common installation locations, or listener on ports 3306/3307 was detected. No server was installed or started.
- Both SQL files parsed successfully with SQLGlot 30.19.0's MySQL dialect (nine CREATE statements and 30 validation statements), with errors raised and no generic-command fallback. The parser was installed in a temporary tool directory, not added as a project dependency.
- The original **14 tests passed** at schema-design time. The final datatype/import review adds regression coverage; see the current results in [database_import.md](database_import.md). These are static/fixture checks, not proof of server-side constraint enforcement.
- A streaming read of all **1,499,494 processed movie rows** found no proposed VARCHAR-width violations. Lookup widths were also checked. Files were read only; no ETL code or datasets were changed.

## Model and keys

Each movie can have multiple genres, production companies, production countries and spoken languages. Each lookup label can be linked to many movies. Junction tables represent these M:N relationships without repeating movie attributes or storing comma-separated lists in relational columns. Their composite primary keys prohibit repeated associations.

```mermaid
erDiagram
    Movie ||--o{ Movie_Genre : has
    Genre ||--o{ Movie_Genre : classifies
    Movie ||--o{ Movie_Company : has
    Production_Company ||--o{ Movie_Company : participates
    Movie ||--o{ Movie_Country : has
    Country ||--o{ Movie_Country : labels
    Movie ||--o{ Movie_Language : has
    Language ||--o{ Movie_Language : labels
```

| Table | Primary key | Foreign keys | ETL CSV |
| --- | --- | --- | --- |
| Movie | movie_id | None | movies.csv |
| Genre | genre_id | None | genres.csv |
| Production_Company | company_id | None | production_companies.csv |
| Country | country_id | None | countries.csv |
| Language | language_id | None | languages.csv |
| Movie_Genre | (movie_id, genre_id) | movie_id → Movie.movie_id; genre_id → Genre.genre_id | movie_genres.csv |
| Movie_Company | (movie_id, company_id) | movie_id → Movie.movie_id; company_id → Production_Company.company_id | movie_companies.csv |
| Movie_Country | (movie_id, country_id) | movie_id → Movie.movie_id; country_id → Country.country_id | movie_countries.csv |
| Movie_Language | (movie_id, language_id) | movie_id → Movie.movie_id; language_id → Language.language_id | movie_languages.csv |

All movie ID columns use `BIGINT UNSIGNED`; all lookup ID columns use `INT UNSIGNED`. PK and FK columns are `NOT NULL`. No ID is `AUTO_INCREMENT`: movie IDs come from TMDB and lookup IDs come from the persistent ETL registry. Preserve those IDs, including gaps reserved for no-longer-active labels.

## Movie attributes

| Column | SQL type | Nullable? | Purpose / evidence |
| --- | --- | --- | --- |
| movie_id | BIGINT UNSIGNED | No | TMDB ID, primary key, positive |
| title | VARCHAR(500) | No | Display/search title; observed maximum 324 characters |
| original_title | VARCHAR(500) | Yes | Original title; maximum 255 |
| release_date | DATE | Yes | Unknown dates allowed; old/future valid dates retained |
| runtime | INT UNSIGNED | Yes | Positive values or analytical null from ETL; no extreme-runtime cap |
| overview | TEXT | Yes | Free text; observed maximum 2,744 UTF-8 bytes |
| tagline | VARCHAR(500) | Yes | Maximum 256 characters |
| status | VARCHAR(30) | Yes | Maximum 15; no fixed ENUM or inferred workflow |
| adult | BOOLEAN | Yes | Explicit 0/1 or null |
| budget | BIGINT UNSIGNED | Yes | Known integer amount or unknown; no currency inferred |
| revenue | BIGINT UNSIGNED | Yes | Handles values exceeding 32-bit range |
| popularity | DECIMAL(20,16) | Yes | Exact cleaned values: up to 4 integer and 16 fractional digits |
| vote_average | DECIMAL(5,3) | Yes | Rating in 0–10 inclusive |
| vote_count | INT UNSIGNED | Yes | Nonnegative count |
| original_language | VARCHAR(10) | Yes | Source code; observed maximum 2 characters |
| imdb_id | VARCHAR(20) | Yes | Text identifier; maximum 10; not assumed unique |
| homepage | VARCHAR(2048) | Yes | URL text; maximum 1,088 |
| poster_path | VARCHAR(255) | Yes | Source asset path; maximum 32 |
| backdrop_path | VARCHAR(255) | Yes | Source asset path; maximum 32 |

Only the title and key are required on Movie. Optional fields have no synthetic zero/empty defaults. Titles are not unique: distinct movies may share a title. There is no unique IMDb ID constraint because the source does not justify it. No `release_year`, `profit` or `ROI` columns or generated columns are stored in the base tables. Stage 2 analytics are defined separately in views and example queries.

### Decimal precision decision

The final read-only scan of all **1,499,494 movies** found a maximum of **4 digits before** and **16 digits after** the popularity decimal point. `DECIMAL(20,16)` is the smallest fixed precision/scale covering both maxima, with a nonnegative range through `9999.9999999999999999`. It represents **every cleaned popularity value exactly**, including the 292 values that would have rounded under the previous `DECIMAL(18,6)`. Movie `1453660` retains `0.1928571428571428`. No processed CSV value was rounded or rewritten. Exact numeric value is preserved; SQL may display additional trailing zeros because scale is fixed. MySQL describes precision and scale in its [DECIMAL reference](https://dev.mysql.com/doc/refman/8.0/en/fixed-point-types.html).

All other reviewed numeric datatypes remain unchanged:

| Field | Retained datatype | Observed non-NULL minimum–maximum | Maximum fractional digits | NULL count |
| --- | --- | --- | ---: | ---: |
| vote_average | DECIMAL(5,3) | 0–10 | 3 | 0 |
| budget | BIGINT UNSIGNED | 1–999,999,999 | 0 | 1,411,281 |
| revenue | BIGINT UNSIGNED | 1–4,999,999,999 | 0 | 1,474,046 |
| runtime | INT UNSIGNED | 1–14,400 | 0 | 474,737 |
| vote_count | INT UNSIGNED | 0–34,495 | 0 | 0 |

All cleaned values fit without overflow, truncation or rounding. Popularity ranges from 0 to 2,994.357, with no NULLs. The integer maxima are below their unsigned 32/64-bit limits; vote averages need at most two integer and three fractional digits. The machine-readable measurements are in [datatype_review.json](datatype_review.json). The import preparation also checks every numeric value, ID, boolean and date before producing transport files.

## Lookup semantics and identity

| Lookup | Columns | Observed longest cleaned name |
| --- | --- | ---: |
| Genre | genre_id INT UNSIGNED; name VARCHAR(100) NOT NULL | 15 |
| Production_Company | company_id INT UNSIGNED; name VARCHAR(255) NOT NULL | 217 |
| Country | country_id INT UNSIGNED; name VARCHAR(100) NOT NULL | 44 |
| Language | language_id INT UNSIGNED; name VARCHAR(100) NOT NULL | 23 |

Every lookup has a unique `name` using **`utf8mb4_bin`**. Thus `Example Studios` and `example studios` remain separate labels. This enforces uniqueness of a cleaned source label, not uniqueness of a verified real-world organization or entity. Movie text uses `utf8mb4_unicode_ci` for case-insensitive display-title search; this does not affect lookup identity.

- `Movie.original_language` remains the source's single language code. It is not a FK to `Language.name`.
- `Language` represents spoken-language display labels only. It has no ISO-code column; names containing semicolons remain intact.
- Production-company IDs are **project surrogate IDs**, not official TMDB company IDs. Current SQL-oriented company CSVs include SAFE and HEURISTIC results. AMBIGUOUS links remain excluded, with exact raw strings and decisions in the existing audits/NoSQL-source CSV. Confidence is not duplicated as a new SQL field here.
- Countries are production-country source labels, including unusual/historical names, not verified ISO entities. Co-occurrence does not establish where a production company is incorporated.
- `Keyword` and `Movie_Keyword` are intentionally absent. The original keyword text has ambiguous flattened boundaries and remains for the later MongoDB stage. This task does not create or connect MongoDB.

`utf8mb4_bin` uses PAD SPACE comparisons: ordinary trailing spaces do not distinguish labels. The ETL already strips outer whitespace, so this fits the cleaned CSV contract. It is not a promise of byte-for-byte identity for arbitrary future untrimmed strings. See the [MySQL collation documentation](https://dev.mysql.com/doc/refman/8.0/en/charset-binary-collations.html).

## Constraints and referential actions

There are **9 primary keys, 8 foreign keys, 4 unique lookup-name constraints, and 17 CHECK constraints**.

- Positive entity IDs. Junction IDs inherit valid positive identities through their mandatory FKs.
- Required title/lookup names reject empty or ordinary-space-only strings using `CHAR_LENGTH(TRIM(...)) > 0`. General Unicode whitespace cleanup remains an ETL responsibility; SQL TRIM here is not an all-Unicode whitespace validator.
- Nullable runtime, budget, revenue and vote count must be nonnegative when present. Their unsigned types also encode this domain. ETL's stricter choice to turn financial/runtime zeros into null remains an analytical policy; the schema itself does not claim every possible zero is invalid.
- Popularity is nonnegative with no percentage-style upper bound. Vote average is between 0 and 10 inclusive. Adult is 0, 1 or null.
- No date-before-today requirement, arbitrary runtime/financial upper cap, company-country relationship, fixed status vocabulary, original/spoken-language equality, or ROI assumption is imposed.

Every FK uses **`ON DELETE RESTRICT ON UPDATE RESTRICT`**. Deleting a movie or lookup entity with live links fails. An intentional removal must first explicitly remove/reassign its junction rows, allowing the application/team to review the affected links. Deleting a junction row never deletes its movie or lookup entity. Stable IDs cannot be changed while referenced. No automatic cascade is introduced, and no constraints are added directly to FK columns that require cascading value changes.

## Index choices

| Table | Secondary index | Intended access path |
| --- | --- | --- |
| Movie | idx_movie_title (title) | Exact and prefix title lookup; not leading-wildcard substring search |
| Movie | idx_movie_release_date (release_date) | Release-period filters and chronological browsing |
| Movie | idx_movie_vote_average (vote_average) | Rating thresholds/ranking |
| Movie | idx_movie_rating_votes_id (vote_average DESC, vote_count DESC, movie_id ASC) | Stage 2C verified top-rated ordering without filesort |
| Movie | idx_movie_popularity (popularity) | Popularity ranking |
| Movie | idx_movie_revenue (revenue) | Revenue thresholds/ranking |
| Movie | idx_movie_language_release (original_language, release_date) | Language equality followed by a date range |
| Movie | idx_movie_status_release (status, release_date) | Status equality followed by a date range |
| Movie_Genre | idx_movie_genre_genre_movie (genre_id, movie_id) | Genre → movies; supports genre FK |
| Movie_Company | idx_movie_company_company_movie (company_id, movie_id) | Company → movies; supports company FK |
| Movie_Country | idx_movie_country_country_movie (country_id, movie_id) | Country → movies; supports country FK |
| Movie_Language | idx_movie_language_language_movie (language_id, movie_id) | Spoken language → movies; supports language FK |

The four unique name indexes also support label lookup. Junction primary keys already start with `movie_id`, so no extra movie-only junction indexes are created. Language/status are leading columns of their composite Movie indexes; redundant single-column indexes on them are omitted. The separate release-date index supports date-only access, which those equality-first composites do not directly provide. Text descriptions, URLs, flags and every numeric column are not automatically indexed. Stage 2C reviewed the populated database's query plans; the retained rating composite reduced the measured top-20 mean from 6,324.50 ms to 4.78 ms at approximately 35.58 MiB additional allocation. The narrower rating index remains unchanged. See [performance evidence and trade-offs](stage2c_performance.md).

Total declared physical indexes: **25 = 9 PK + 4 unique name + 12 secondary**. Reverse junction indexes explicitly express both columns; InnoDB also retains primary-key values in secondary indexes.

## MySQL/MariaDB compatibility

The verified deployment target is **MySQL 8.4.13**, including mixed descending/ascending index key parts. The older compatibility notes below do not establish equivalent query plans or physical descending-index support on other server versions.

- **CHECK enforcement:** MySQL began enforcing CHECK constraints in 8.0.16; earlier versions could parse and ignore them. MariaDB introduced support in 10.2.1. These are feature floors, not recommendations to deploy obsolete versions. Use a supported server release and verify checks remain enabled. The schema uses plain named CHECK syntax without MySQL-only enforcement modifiers. Sources: [MySQL CHECK reference](https://dev.mysql.com/doc/refman/8.0/en/create-table-check-constraints.html), [MariaDB 10.2.1 release notes](https://mariadb.com/docs/release-notes/mariadb-community-server-release-notes/old-releases/release-notes-mariadb-10-2-series/mariadb-1021-release-notes), [MariaDB constraints](https://mariadb.com/docs/server/reference/sql-statements/data-definition/constraint).
- **Character set and collation:** every table explicitly uses `ENGINE=InnoDB` and `CHARACTER SET utf8mb4`. Lookup name columns explicitly use the broadly shared `utf8mb4_bin`; no MySQL-specific `utf8mb4_0900_*` collation is used. Case-sensitive lookup uniqueness therefore does not depend on the server's default collation.
- **Index/row format:** every table requests `ROW_FORMAT=DYNAMIC`. The full 500-character utf8mb4 title key can require 2,000 bytes, and the full 255-character company-name key 1,020 bytes. This design targets the standard 16 KiB InnoDB page configuration with a 3,072-byte key limit. Nonstandard smaller pages and legacy 767-byte configurations may reject these indexes; confirm settings rather than silently shortening unique name indexes. Sources: [MySQL InnoDB limits](https://dev.mysql.com/doc/refman/8.0/en/innodb-limits.html), [MariaDB row formats](https://mariadb.com/docs/server/server-usage/storage-engines/innodb/innodb-row-formats/innodb-row-formats-overview).
- **Booleans:** BOOLEAN is an integer alias in these engines, so the explicit `adult IN (0,1)` check matters. The prepared importer explicitly maps CSV `True`/`False` to 1/0. See [MySQL numeric type syntax](https://dev.mysql.com/doc/refman/8.0/en/numeric-type-syntax.html).
- **Import contract:** empty CSV fields represent SQL NULL; literal text `NA`, `None`, `null`, etc. is preserved. The prepared importer uses separate escaped transport files, UTF-8, enabled FK/unique checks and explicit diagnostics guards. Strict SQL mode alone is insufficient for LOCAL loads. See [database_import.md](database_import.md).
- **Identifier case:** table names use the requested `Movie`, `Movie_Genre`, etc. Linux and Windows deployments can differ in `lower_case_table_names`; use the exact spelling consistently. Table-name casing is separate from the `utf8mb4_bin` comparison of label values.
- **Metadata:** `sql/schema_validation.sql` includes index direction (`COLLATION` A/D); SHOW CREATE TABLE provides effective DDL. Metadata alone does not prove constraint enforcement; the historical Stage 1B report records the completed live enforcement tests.

## Fresh deployment and validation

`sql/schema.sql` remains reusable table DDL with no database creation or import commands. `create_database.sql` creates/selects `movie_industry_db` and includes that finalized schema. Creation and import are complete; do not rerun them against the existing database. For a separately authorized fresh deployment, [database_import.md](database_import.md) describes the loading sequence; apply `sql/views/analytics_views.sql` after base tables exist. The retained index is already live and must not be recreated there.

`CREATE TABLE` deliberately has no `IF NOT EXISTS`: an existing table with an incompatible definition must not be silently accepted. There is no DROP/reset script. MySQL/MariaDB DDL is not a portable multi-statement transaction; a failed table creation may leave earlier statements applied. Inspect errors and the selected schema before continuing rather than treating the entire file as atomically rolled back.

Run local regression checks without a database using:

```text
python -m unittest discover -s tests -v
```

The historical schema-design checks were followed by successful Stage 1 deployment/import and Stage 2 search, analytics and performance verification. MongoDB implementation is the next planned stage; it has not started.
