# MovieDB — Movie Industry Intelligence Platform

**Singapore Institute of Technology · INF2003 Database Systems · Group 16**  
**Final project report · November 2026**

## 1. Introduction

MovieDB investigates how relational and document databases support different tasks using the same movie dataset. Its objectives are to provide repeatable movie discovery, analyse recorded industry activity, retrieve complete movie profiles and demonstrate persistent create, read, update and delete operations. These objectives address the INF2003 requirement for meaningful implementation of both database models [1].

MySQL serves discovery and five dashboards; MongoDB supplies profiles and separate comparison queries. Demo Movies demonstrates transactional writes and recovery without changing the imported catalogue. Explicit populations, integrity checks and recorded verification establish the scope of correctness.

## 2. System Architecture Design and Requirements

### 2.1 Dataset and preparation

The project uses a fixed local copy of Asaniczka's TMDB-derived Kaggle dataset, `TMDB_movie_dataset_v11.csv`, containing 24 columns [2]. A recorded SHA-256 fingerprint identifies the input independently of publisher updates. The snapshot contains film metadata, ratings, financial values and comma-delimited associations; it is not a complete or independently audited industry census.

*Table 1. Reconciliation of source rows and imported films [3].*

| Preparation stage | Records |
| --- | ---: |
| Source rows, excluding header | 1,500,883 |
| Duplicate occurrences removed | −1,364 |
| Distinct IDs after source-row selection | 1,499,519 |
| Selected records rejected for unusable titles | −25 |
| Final movies imported into each catalogue | **1,499,494** |

Duplicate resolution selects a complete row using usable-field scores, valid vote count, popularity and finally source order; decisions are recorded. Unusable titles are rejected. Zero or negative budget, revenue and runtime become analytical nulls; valid zero ratings, vote counts and popularity remain zero. Database constraints separately permit nonnegative amounts.

Commas within company names make automatic splitting ambiguous. The ETL retained accepted links but withheld 735 candidate links from 596 ambiguous rows, preserving source text and parsing provenance. Persistent lookup registries assign stable project label IDs; company IDs do not establish authoritative corporate identity. These decisions preserve uncertainty without inventing relationships [3].

### 2.2 Functional requirements and analytical scope

Functional requirements cover search/filtering, rankings, profiles, five reports and isolated Demo CRUD. Quality requirements include repeatable populations, exact numerical handling, visible missing data, bounded requests, recoverable writes and accessible table alternatives. These guide the storage boundaries and metric rules [4–7].

Application eligibility is applied at query time, without deleting imported records. Discovery and analytics deliberately use different populations [5].

*Table 2. Current application populations; the cutoff is fixed at 24 November 2026.*

| Use | Eligibility and verified population |
| --- | --- |
| Search, genre/date discovery, profiles and Highest Revenue | At least 1,000 votes and a known release date on or before the cutoff: **3,940 films** before feature-specific conditions. Highest Revenue additionally requires positive reported revenue. |
| Top Rated | The same date rule and at least 10,000 votes: **271 eligible films**, with at most 20 returned. |
| Five analytical dashboards | Source status `Released`, dated 1 January 1888 through the cutoff: **1,119,487 films**, with no base vote threshold. |
| Analytical audience-rating averages | Known rating and at least 1,000 votes within the relevant analytical group. |

No adult-content exclusion is applied. Out-of-scope records remain in storage. The fixed boundary makes results reproducible; source-reported status is not independently verified release evidence. Financial measures have additional reporting requirements described in Section 4.2.

### 2.3 Architecture and data flows

Flask validates requests and renders pages. A TMDB ID connects discovery to MongoDB profiles. All five dashboards execute MySQL queries on demand; standalone MongoDB pipelines serve comparison work. Bootstrap, fonts and Chart.js are local; remote posters have a fallback. Exact tables accompany charts [4–6].

```mermaid
flowchart LR
    Browser["Browser"] --> Flask["Flask request handlers"]
    Flask -->|Discovery and five dashboards| SQL[("MySQL imported catalogue")]
    Flask -->|Profile by TMDB ID| Mongo[("MongoDB imported movies")]
    Flask -->|Demo reads and transactions| Demo[("MySQL demo schema")]
    Flask -->|After commit or explicit retry| Sync["Synchronisation code"]
    Sync -->|Read revision and acknowledge| Demo
    Sync -->|Conditional projection| Projection[("MongoDB demo profiles")]
```

*Figure 1. Application request paths. Catalogue and Demo SQL schemas share one server; Demo MongoDB uses a separate authenticated process. Synchronisation is invoked by application operations, not a background replication service.*

## 3. Implementation Details of Relational and Non-relational Databases

### 3.1 Relational implementation — MySQL

#### 3.1.1 Database design and constraints

The catalogue has nine base tables: `Movie`, four label lookups and four junctions. `Movie` contains 19 scalar attributes identified by TMDB ID. Each lookup stores a label once; each junction's composite primary key identifies one movie–label pair. This separates repeating groups and avoids storing lookup names on every relationship row. Under the project's movie-ID and label-ID dependencies, the model follows third normal form; normalization does not resolve source-label ambiguity [4].

```mermaid
erDiagram
    direction LR
    Movie {
        BIGINT movie_id PK "unsigned"
        VARCHAR title "500; required"
        DATE release_date "nullable"
        VARCHAR status "30; nullable"
        BIGINT budget "unsigned; nullable"
        BIGINT revenue "unsigned; nullable"
        DECIMAL vote_average "5,3; nullable"
        INT vote_count "unsigned; nullable"
        DECIMAL popularity "20,16; nullable"
        BOOLEAN adult "nullable"
        VARCHAR original_language "10; nullable"
    }
    Genre {
        INT genre_id PK "unsigned"
        VARCHAR name UK "100; required"
    }
    Production_Company {
        INT company_id PK "unsigned"
        VARCHAR name UK "255; required"
    }
    Country {
        INT country_id PK "unsigned"
        VARCHAR name UK "100; required"
    }
    Language {
        INT language_id PK "unsigned"
        VARCHAR name UK "100; required"
    }
    Movie_Genre {
        BIGINT movie_id PK, FK
        INT genre_id PK, FK
    }
    Movie_Company {
        BIGINT movie_id PK, FK
        INT company_id PK, FK
    }
    Movie_Country {
        BIGINT movie_id PK, FK
        INT country_id PK, FK
    }
    Movie_Language {
        BIGINT movie_id PK, FK
        INT language_id PK, FK
    }
    Movie ||--o{ Movie_Genre : has
    Genre ||--o{ Movie_Genre : classifies
    Movie ||--o{ Movie_Company : has
    Production_Company ||--o{ Movie_Company : credits
    Movie ||--o{ Movie_Country : has
    Country ||--o{ Movie_Country : identifies
    Movie ||--o{ Movie_Language : has
    Language ||--o{ Movie_Language : identifies
```

*Figure 2. Catalogue ERD with selected Movie attributes; the complete 19-column definition is in the submitted DDL [4]. Junction IDs are required unsigned integers matching their parent types. Each junction pair forms one composite primary key. Original-language code is separate from spoken-language associations.*

Nine primary keys, eight foreign keys, four unique lookup-name constraints and 17 checks protect the catalogue. Checks reject empty titles, invalid identifiers and out-of-range known ratings. Foreign-key actions use `RESTRICT`, requiring explicit relationship maintenance before parent removal. Unknown optional values remain `NULL`.

#### 3.1.2 Queries, indexes and advanced techniques

Bound parameters and escaped wildcard characters make title search a literal prefix search. Genre/date filtering uses a junction join and a start-inclusive, end-exclusive interval. Rankings apply eligibility predicates before limiting, with movie ID resolving ordering ties. The curated Inception search returns one result, TMDB 27205 [5].

The title B-tree supports prefix discovery; the `(vote_average DESC, vote_count DESC, movie_id ASC)` index supports rating order. Revenue and status/release-date indexes serve financial ordering and eligible date ranges. Junction primary keys support movie-to-label traversal; reverse indexes support label-to-movie traversal. Availability does not guarantee index selection: saved plans show different access paths for narrow and broad intervals [4, 5, 9].

Current dashboards aggregate eligible base-table rows, rather than querying historical `_min100` views. The genre query joins only its selected dimension, avoiding multiplication across independent company, country and language associations. Its core expressions are:

```sql
COUNT(*) AS movie_count,
COUNT(CASE WHEN m.vote_count >= 1000
           THEN m.vote_average END) AS rated_movie_count,
AVG(CASE WHEN m.vote_count >= 1000
         THEN m.vote_average END) AS avg_rating
```

*Listing 1. Expressions from the current genre aggregation; the surrounding query applies genre, release-status and date predicates [4]. `COUNT` and `AVG` exclude null rating expressions without excluding films from the release count.*

Financial sums and ratios use decimal arithmetic. Casting unsigned amounts to signed decimal before subtraction permits negative differences. Median ROI uses `ROW_NUMBER()` and a partition count over positive budget/revenue pairs, ordered by ratio and movie ID. Averaging positions `FLOOR((n+1)/2)` and `FLOOR((n+2)/2)` handles odd and even groups. An outer join preserves years without pairs as unknown ROI. The filtered financial base is materialized once for reuse by annual aggregates and median calculation; saved plans confirm this without an additional full-base scan [9].

#### 3.1.3 Relational CRUD and transactions

Demo Movies exposes title, release date, budget and vote average in separate writable stores. MySQL owns the editable state and a permanent revision registry. A restricted writer calls stored procedures within an explicit transaction. Creation checks identity ownership; editing and deletion lock the registry row with `FOR UPDATE` and reject an unexpected revision. The movie mutation and revision change commit together, or roll back on failure. CSRF-protected POST forms and deletion confirmation guard browser actions [7].

### 3.2 Non-relational implementation — MongoDB

#### 3.2.1 Document design and validation

MongoDB stores one document per imported movie in `movie_industry_db.movies`. BSON Int64 `_id` preserves the TMDB identity. Scalar metadata accompanies nested `ratings` and `financials`, plus arrays of genre, company, country and language ID/name pairs. Ratings and popularity use Decimal128; monetary integers use Int64 after width checks. Dates represent the source calendar date at midnight UTC. Optional keyword text and raw association/parse provenance preserve information unsuitable for confidently normalized links [6].

Strict schema validation rejects invalid structures and types. Loader validation additionally checks source identities, resolved labels and distinct association IDs; these are not MongoDB foreign keys. Empty arrays mean no accepted links, not proof that the film lacks those real-world relationships.

#### 3.2.2 Retrieval, indexes and aggregation

Four retained indexes comprise `_id_` and compound indexes for rating/votes/ID, revenue/ID and embedded genre/date/ID. The latter indexes array membership. `get_movie_profile()` performs one bounded `find_one` using the TMDB ID **and the current curated eligibility predicate**; a direct URL cannot bypass that policy. Historical comparison of Inception's document with SQL joins confirmed matching IDs/names for three genres, three companies, two countries and four languages [6, 8].

Four standalone discovery scripts and five aggregation pipelines demonstrate additional document queries. The implemented genre pipeline follows:

```text
$match (genre membership and release-date interval)
→ $unwind (genres)
→ $match (requested genre element)
→ $group (genre/year; release and metric-qualified counts)
→ $project → $sort → $limit
```

*Listing 2. Principal stages of the standalone genre pipeline [6]; optional post-group year filtering is omitted from this outline.*

The first match reduces documents before expansion. The second is essential: a matched Action film may also contain Adventure, which must not enter an Action-only result. Loader-enforced distinct genre IDs prevent duplicate contributions within a film. Financial comparison pipelines also use decimal conversion and distinguish an all-unknown sum from zero.

These scripts preserve historical comparison semantics, including 100-vote rating measures and populations predating current release-status/date rules. They do not establish parity with today's broader dashboards or 10,000-vote ranking. Embedding makes profile retrieval convenient but duplicates labels; correcting a shared label requires coordinated updates rather than one lookup-row change.

#### 3.2.3 Document CRUD

In the separate Demo collection, `insert_one` creates a projection, `find_one` retrieves or verifies it, and conditional `update_one` changes only the expected owned revision. Deletion uses `$unset` to remove shared fields while retaining a tombstone. These are actual document operations; the imported collection remains read-only in the application. Their coordination with SQL is described below [7].

### 3.3 Cross-database synchronisation and recovery

```mermaid
sequenceDiagram
    participant F as Flask
    participant S as MySQL Demo
    participant M as MongoDB Demo
    F->>S: Validate/lock; mutate record and revision
    S-->>F: Commit confirmed
    F->>S: Read committed revision
    F->>M: Apply conditionally or verify matching projection
    M-->>F: Projection result
    F->>S: Acknowledge verified revision
    S-->>F: Acknowledgement result
```

*Figure 3. Successful synchronisation sequence. A failed or uncertain step leaves a visible unresolved state; later explicit recovery checks durable state rather than assuming success.*

MySQL transactions and individual MongoDB document updates have their own atomic boundaries. There is no single distributed transaction. After a confirmed SQL commit, revision-aware MongoDB writes prevent older work from overwriting newer content. Retrying verifies an already-applied projection and can complete a missed acknowledgement. An uncertain SQL commit is not blindly replayed. Acknowledgement itself checks the revision, preventing confirmation of outdated state [7].

Deletion removes the active SQL row and projected fields but retains the reserved ID/deletion revision in the registry and a MongoDB tombstone. These markers prevent stale retries from resurrecting deleted content. Recovery is explicitly invoked; no automatic background synchronisation or bounded replication delay is claimed. The imported catalogue is outside this write domain.

## 4. Discussions

### 4.1 SQL versus NoSQL trade-offs

*Table 3. Workload-specific benefits and costs of the implemented models [4, 6–8].*

| Concern | MySQL | MongoDB |
| --- | --- | --- |
| Relationships | Shared lookup rows and foreign keys protect references. | Embedded ID/name pairs supply a self-contained profile; loader checks replace cross-collection referential constraints. |
| Analytical work | Joins, conditional aggregation and window functions implement the five current dashboards. | Separate pipelines demonstrate array expansion and grouping, using explicitly historical policies. |
| Profile retrieval | Independent relationship queries avoid multiplying dimensions. | One identity lookup returns the film and its association arrays. |
| Updates and maintenance | Transactions coordinate Demo rows and revisions; one lookup change updates a shared label. | A document update is atomic, but repeated labels require multi-document maintenance. |

Historical matched-query results apply only to their recorded predicates. Index experiments support workload-specific access paths, but differing cache conditions and timing boundaries prevent a universal speed ranking [8]. Either model can support profiles and aggregation; the division follows the implemented workload.

Two representations duplicate data and storage, add service dependencies and require synchronisation state and recovery logic. These costs support the comparative project objective but would need reassessment for frequent catalogue refreshes.

### 4.2 Analytical findings and interpretation

#### 4.2.1 Genre releases and rating contributors

Action in 2019 has **1,496 qualifying releases**, of which **42 films** contribute to the audience-rating average [5]. Only approximately 2.81% of counted releases meet that metric's requirements. Applying a 1,000-vote filter to the entire query would misleadingly reduce the release count to 42. Conditional aggregation preserves the broader count while exposing the smaller rating denominator. The release-year line chart plots releases, not rating contributors, with exact values in its table. Apparent changes describe this snapshot's recorded coverage and cannot alone establish causes or complete industry trends.

#### 4.2.2 Reported financial amounts and outlier-sensitive ROI

For films released during 2018–2020, the broader population contains **129,762 films**. Table 4 sums the verified annual results [9].

*Table 4. Reported finances for 2018–2020 release cohorts; contributing populations differ.*

| Measure | Reported amount or count | Contributing films |
| --- | ---: | ---: |
| Total reported revenue | US$79,415,450,163 | 2,085 |
| Total reported production budgets | US$25,855,561,285 | 7,513 |
| Both budget and revenue strictly positive | 1,236 films | 1,236 |

The monetary totals must not simply be subtracted: their populations differ. Matched-film totals and differences use only positive pairs, approximately **0.95%** of this release cohort. Annual lines group amounts by movie release year, not necessarily the calendar year in which revenue was earned. Reporting coverage remains visible and counts movies rather than money.

For each positive pair, the project's ROI ratio is `(revenue − production budget) / production budget`; displayed percentages multiply it by 100. In **2019**, the same **412 films** yield **median ROI 33.33%** and **arithmetic mean ROI 573,290.10%**. The mean weights film ratios equally, so extremely small reported budgets can produce enormous ratios. The median selects the middle ratio, averaging the two middle values for even populations, and is more resistant to extremes. It is shown first while the mean and shared contributor count remain visible [9].

Neither ROI nor revenue minus production budget represents net profit or an actual investor return: marketing, distribution costs, revenue shares and other expenses are absent. Median robustness does not correct selective reporting or inaccurate records. No tiny-budget exclusion, new vote threshold or outlier trimming is applied. Missing values remain unknown, including ROI for years without positive pairs.

Complete amounts use thousands separators without K/M/B abbreviations. USD is the adopted reporting convention, but the snapshot contains no per-film currency code or conversion history, and its currency provenance is not independently confirmed. No exchange-rate or inflation adjustment is applied. Decimal results are retained, with display rounding distinguished from stored precision [9].

#### 4.2.3 Supporting association analyses

Company, country and spoken-language dashboards describe separate many-to-many relationships. They rank the top five labels after eligibility filtering and provide association counts and available supporting measures. BBC has **3,506 company associations but only two rating contributors**, illustrating why a company average needs its denominator [5]. Country associations are production credits, not nationality or filming locations; spoken languages differ from original-language codes. A film may contribute to several labels, so totals across groups do not equal unique movies or market shares. Company/country bars and the language lollipop chart support comparison, with tables preserving the figures.

### 4.3 Scalability and performance

The 1,499,494-film import demonstrates dataset scale, not multi-user throughput. Indexed lookups, staged top-five aggregation and reuse of the filtered financial base reduce work, but a small output limit does not bound the rows scanned. The implementation has no demonstrated horizontal scaling or high-availability deployment. Larger workloads would require representative load tests and plan review before considering cached aggregates or replicated services; these are possible improvements, not implemented capabilities [4, 9].

Financial queries retain a ten-second server limit and eleven-second cursor timeout. Recorded query times were **2.770 seconds** for one year, **8.237 seconds** for 2018–2020 (**7.454** on repeat), and **7.588 seconds** for 2001–2020. Plans confirmed shared financial-base materialization; a stricter diagnostic limit produced the expected timeout error. These local observations do not establish cold-cache, concurrent-load or cross-engine guarantees. A longer range is not necessarily slower because the optimizer may choose another access path [9].

### 4.4 Reliability and verification

On 27 November, **181 Python tests ran: 180 passed and one opt-in live test skipped**. Financial checks verify preserved metrics and median edge cases; historical integration checks demonstrate revisions 1/2/3. Failure and browser tests cover recovery and presentation, without establishing complete WCAG compliance. Appendix A.1 separates dates and scopes [7, 9, 10].

Revision checks and explicit retries provide recovery, not continuous availability. Local assets reduce external dependencies, but stopped database services still interrupt their respective routes. Recovery depends on durable state and operator action; a journalled MongoDB acknowledgement is not a multi-node failover guarantee.

During the 26 November audit, stopped databases caused bounded 503 responses. Populated visual checks used fixtures, not live CRUD. Service preflight remains necessary; fresh-package restoration was not established.

### 4.5 Security and deployment boundaries

The launcher binds to `127.0.0.1` with debug mode disabled. Parameterised SQL, input validation, Demo CSRF tokens and loopback/Host checks reduce injection and unwanted browser-write risks. Imported SQL reads, Demo writes and acknowledgements use separate restricted identities. Demo activation verifies targets and privileges; its authenticated MongoDB account is restricted to finding, inserting and updating Demo documents [4, 7].

These controls support a local demonstration, not public deployment. The catalogue MongoDB process uses the existing unauthenticated loopback trust boundary, so other local software is not excluded by database authentication. Loopback checks are not user authentication. Internet deployment would require authenticated users, transport protection, secured catalogue access and deployment review; these safeguards have not been claimed or tested here.

### 4.6 Limitations and possible improvements

Source incompleteness, ambiguous names and unverified currency provenance limit interpretation. Improvement priorities are authoritative review of flagged links, clean-package restore testing and bounded load measurements. Catalogue refreshes would require versioned imports, renewed policy evidence and reconciliation with reserved Demo IDs. Missing values and outliers should remain explicit; more dashboards would not resolve these limitations.

## 5. Reflection and Takeaways

The project changed how we distinguish data preparation from analytical policy. Retaining the full snapshot while separating curated discovery from broader analytics showed us that a useful filter for browsing can distort a release-count question. In future work, we would define each metric and its denominator before designing the interface. The 1,496-release/42-rating example made that lesson concrete [5].

We also learned to treat uncertainty as part of the model. Withholding ambiguous company links and keeping missing finances unknown was more defensible than forcing complete-looking records. The median/mean investigation showed that a mathematically correct calculation can still be misleading without coverage and source context [3, 9].

Cross-database CRUD moved our attention from successful writes to durable intermediate states. Revision checks, acknowledgements and tombstones made failures explainable. We would design ownership and recovery rules earlier in another project, rather than considering synchronisation complete when both writes succeed once [7].

Finally, integration requires a shared account of what the system currently does. The final review exposed obsolete counts and policies in reports and scripts despite updated application behaviour. Our takeaway is to tie documentation and comparison results to explicit dataset and policy versions, and to review them with each change. This would make team handoffs clearer and reduce contradictory claims without expanding feature scope.

## 6. References

1. Singapore Institute of Technology. *INF2003 Database Systems Group Project Description*, 2026, final-report requirements and assessment criteria. Course brief supplied through XSite.
2. Asaniczka. *Full TMDB Movies Dataset 2024 (1M Movies)*. [Kaggle dataset publication](https://www.kaggle.com/datasets/asaniczka/tmdb-movies-dataset-2023-930k-movies). Project snapshot: `TMDB_movie_dataset_v11.csv`; [input inspection and fingerprint](../dataset_inspection_report.md).
3. MovieDB Group 16. *Dataset preparation and reconciliation*, 2026. [ETL contract](../README_ETL.md); [ETL audit](../data/audit/etl_summary.md); [SQL import validation](stage1cb_import_results.json); [MongoDB publication validation](stage3cb_mongodb_import_results.json).
4. MovieDB Group 16. *Relational and application implementation*, current submitted source. [Catalogue DDL](../sql/schema.sql); [search](../app/movies.py); [rankings](../app/rankings.py); [analytics SQL](../app/analytics.py); [routes](../app/routes.py); [local launcher](../run_app.py).
5. MovieDB Group 16. *Current discovery and broader analytics policies*, 25 November 2026. [Discovery constants](../app/catalogue.py); [discovery verification](catalogue_policy_verification.json), discovery/ranking results only; [broader analytics policy](analytics_policy.md); [broader analytics results and plans](analytics_policy_verification.json). The latter supersedes earlier analytics populations.
6. MovieDB Group 16. *MongoDB implementation and comparison pipelines*, 2026. [Loader and validator](../src/database/load_mongodb.py); [index definitions](../mongodb/indexes/create_indexes.js); [profile lookup](../app/profiles.py); [genre pipeline](../mongodb/aggregations/genre_trends.js); [historical aggregation verification](stage3db_mongodb_aggregation_results.json).
7. MovieDB Group 16. *Separate Demo storage, transactions and recovery*, 2026. [Deployed design](stage4d4_separate_demo.md); [procedures](../sql/proposals/stage4d4_separate_demo.sql); [transactions](../app/demo_movies.py); [synchronisation](../app/demo_sync.py); [Demo activation](../app/demo_setup.py); [request guards](../app/demo_ui.py); [17 November integration verification](stage4e2_final_verification.md).
8. MovieDB Group 16. *SQL versus NoSQL technical comparison*, historical Stage 4E-1. [Comparison discussion](sql_vs_nosql_comparison.md); [captured document, query and metadata evidence](stage4e1_readonly_evidence.json). Historical query equivalence applies only to recorded predicates.
9. MovieDB Group 16. *Financial display, investigation and median/mean verification*, 26 November 2026. [Currency and display limitations](financial_display.md); [ROI investigation](financial_roi_investigation.md); [median implementation and timings](financial_roi_option_c.md); [numerical, plan and browser evidence](financial_roi_option_c_verification.json).
10. MovieDB Group 16. *Automated and browser verification*, 2026. [Submitted Python tests and verification tools](../tests/); [chart regression evidence](analytics_chart_verification.json). The Python suite was rerun on 27 November; the additional 26 November read-only website audit is reported with its fixture and service-availability limitations in Section 4.4 and Appendix A.1.

## 7. Appendix

### A.1 Detailed verification evidence

*Table A1. Verification evidence separated by scope and date [5, 7–10].*

| Evidence | Result and boundary |
| --- | --- |
| Import validation | ETL reconciliation and SQL/MongoDB publication records establish the 1,499,494-film snapshot and accepted associations. |
| Current policy verification, 25 November | Recorded queries establish Table 2 populations, one curated Inception result, and the 1,496/42 Action distinction. Earlier curated-only analytics are superseded. |
| Financial verification, 26 November | Independent decimal calculations and read-only MySQL fixtures cover odd/even medians, ties, negative/zero/positive ratios, empty populations and precision. Existing amounts, means and coverage matched before/after median implementation, including a 20-year comparison. |
| Historical integrated CRUD, 17 November | Recorded create/edit/delete reached acknowledged revisions 1/2/3; catalogue counts remained unchanged. Separate disposable-service tests exercised outages, stale acknowledgements, deadlocks and lost commit replies. |
| Automated suite, repeated 27 November | **181 Python tests run: 180 passed, one opt-in live test skipped.** This suite does not itself repeat full-population integration checks. |
| Browser regression evidence | Recorded chart/ROI fixtures cover desktop, tablet and narrow mobile widths, exact-value interactions, empty/missing results and reduced motion. The 26 November audit checked 56 page/width combinations without document overflow or uncaught JavaScript errors; 12 sampled accessibility scans reported no violations. Fixture rendering is not live-data verification or complete WCAG certification. |

### A.2 Supporting source and reproduction

The submitted DDL provides all Movie attributes beyond Figure 2's selected fields. The linked evidence files in References 5 and 9 preserve query rows, plans and financial precision checks. Python tests are reproducible with `python -m unittest discover -s tests -v` in the configured project environment. Live database verifiers are separate, opt-in checks requiring the documented services and credentials; a unit-test pass does not imply they were run. The [user manual](user_manual.md) describes startup and workflows. The supplemental 26 November website audit outputs were generated outside the repository; its numerical findings in Table A1 should be distinguished from the archived chart/ROI evidence linked in References 9–10.
