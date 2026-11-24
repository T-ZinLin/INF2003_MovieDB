# MovieDB — Movie Industry Intelligence Platform

**Singapore Institute of Technology · INF2003 Database Systems · Group 16**  
**Final project report draft · November 2026**  
Complete the XSite cover with the team members, student IDs and submission date.

> **Current application scope (25 November 2026):** discovery and analytics now use movies with at least 1,000 votes and known release dates through 24 November 2026; Top Rated uses 10,000 votes. The source dataset remains intact. Current counts and query verification are in [Catalogue policy](catalogue_policy.md). Earlier Stage 2/4E populations, timings and comparisons below remain historical evidence; they must not be presented as results of the filtered application. Retake current UI screenshots before submission.

## 1. Introduction and objectives

A film analyst who asks “How many Action films were released in 2019?” needs a consistent definition of genre, a release date and a count at the movie level. A reader who selects one of those films needs its synopsis, ratings, languages and production credits together. MovieDB serves both tasks from a single TMDB snapshot. Its objectives are to make discovery repeatable, preserve the meaning of incomplete source data and support edits that leave the research catalogue intact.

The application assigns structured search and aggregation to MySQL. MongoDB holds one document per film for the profile page. Both representations retain the TMDB movie ID. A third use case, editing a demonstration movie, tests what happens when two databases must agree after a write. That use case led to a separate write domain with explicit revision tracking. [Architecture and implementation evidence](sql_vs_nosql_comparison.md)

## 2. Dataset and preparation

The source was Asaniczka’s *Full TMDB Movies Dataset 2024 (1M Movies)* on Kaggle. The project used a fixed local copy of `TMDB_movie_dataset_v11.csv` with 24 columns. Titles, financial values, ratings and dates appeared alongside comma-delimited labels. The local snapshot determines the population reported here. Its recorded SHA-256 digest identifies the input independently of subsequent changes to the public dataset. [Dataset publication](https://www.kaggle.com/datasets/asaniczka/tmdb-movies-dataset-2023-930k-movies) · [Snapshot inspection](../dataset_inspection_report.md)

| Table 1. Population reconciliation | Records |
| --- | ---: |
| Source rows, excluding header | 1,500,883 |
| Extra occurrences of repeated TMDB IDs | −1,364 |
| Distinct IDs after selecting a source row | 1,499,519 |
| Selected rows rejected for a missing or whitespace-only title | −25 |
| Movies published to each catalogue | **1,499,494** |

Of 1,017 repeated IDs, 977 had conflicting values. The ETL scored usable fields on each candidate, broke ties by valid vote count and popularity, then by earliest source row. It kept the winning row intact and recorded the decision. This rule produces a reproducible selection without assuming that source order measures freshness. Zero or negative budget, revenue and runtime became analytical nulls. Valid zero ratings and vote counts were retained. An average budget therefore describes movies with reported budgets. Its coverage must accompany the average. [ETL rules](../README_ETL.md) · [Reconciliation counts](../data/audit/etl_summary.md)

Company names presented a different problem. A comma could separate two companies or form part of one company’s name. The ETL accepted confidently parsed links and documented heuristic decisions. It withheld 735 candidate links from 596 ambiguous rows. The document model retains source text and parsing provenance so a reader can investigate an absent credit. A persistent registry supplied stable project IDs for cleaned labels. These IDs identify labels in this dataset and do not establish corporate identity. [ETL audit](../data/audit/etl_summary.md) · [Document model](mongodb_document_model.md)

## 3. System architecture

Flask receives browser requests, validates inputs and renders HTML. A discovery result carries its TMDB ID and a bounded return context into the profile route. The profile route retrieves one MongoDB document. The five web reports execute MySQL queries on submission. Chart.js draws selected counts while HTML tables preserve the exact values and remain usable independently of the chart. [Application routes](../app/routes.py) · [Analytics implementation](../app/analytics.py)

```mermaid
flowchart LR
    Browser["Browser · HTML forms and charts"] --> Flask["Flask"]
    Flask -->|Discovery and reports| SQL[("MySQL · imported catalogue")]
    Flask -->|Profile by TMDB ID| Mongo[("MongoDB · imported movies")]
    Flask -->|Demo transaction| Demo[("MySQL · movie_demo")]
    Demo -->|Committed revision| Sync["Flask synchronisation code"]
    Sync -->|Apply or verify revision| Projection[("MongoDB · demo_profiles")]
    Sync -->|Acknowledge verified revision| Demo
```

*Figure 1. Request paths and write boundaries. The two SQL schemas share one server. The demo Mongo collection runs on its own authenticated process. Synchronisation applies only to demo records.*

## 4. Relational design and implementation

The catalogue has nine base tables. `Movie` stores 19 film attributes under a TMDB primary key. Four lookup tables hold genres, production companies, countries and spoken languages. Each junction row identifies a single movie–label association. Its composite primary key rejects duplicate pairs, and its foreign keys require both endpoints to exist. The four dimensions can vary independently. Joining all four before counting would multiply rows for films with several labels in more than one dimension. [Relational schema](relational_schema.md) · [Implemented DDL](../sql/schema.sql)

```mermaid
erDiagram
    Movie ||--o{ Movie_Genre : has
    Genre ||--o{ Movie_Genre : classifies
    Movie ||--o{ Movie_Company : has
    Production_Company ||--o{ Movie_Company : credits
    Movie ||--o{ Movie_Country : has
    Country ||--o{ Movie_Country : identifies
    Movie ||--o{ Movie_Language : has
    Language ||--o{ Movie_Language : identifies
```

*Figure 2. Catalogue ERD. Each junction holds two foreign keys, together its primary key. Each parent may have zero or more links. Original-language code is a scalar movie attribute distinct from the spoken-language links.*

Nine primary keys, eight foreign keys, four unique constraints and 17 checks enforce the catalogue contract. For example, unique lookup names prevent duplicate labels and a rating check bounds known values. A wide integer accommodates the largest reported revenue, 4,999,999,999. Prefix search uses a bound, escaped literal and orders ties by movie ID. Genre filtering joins the selected label to its films and accepts a start-inclusive, end-exclusive release window. The rating ranking requires at least 100 votes. The revenue ranking takes positive reported values. Both return at most 20 films with deterministic tie breaks. [Schema review](relational_schema.md) · [Discovery queries](../sql/queries/) · [Verified results](stage4e2_final_verification.md)

Five views define analytical measures. This excerpt selects a single genre and year from a view that has already grouped movie–genre links. The two counts expose the difference between all releases and films eligible for the rating average.

```sql
SELECT release_year, movie_count, rated_movie_count_min100, avg_rating_min100
FROM v_genre_year_analytics
WHERE genre_name = 'Action' AND release_year >= 2019 AND release_year < 2020;
```

The verified release count was 1,497. The financial report similarly distinguishes known budgets, known revenues and films with both positive values before calculating paired measures. For company, country and language comparisons, the application first identifies the leading labels by association count, then computes the detailed statistics for those labels. This preserves the measures while bounding later joins. [View definitions](../sql/views/analytics_views.sql) · [Dashboard queries](../app/analytics.py)

## 5. MongoDB design and implementation

In `movie_industry_db.movies`, a BSON 64-bit `_id` preserves the TMDB ID. A document contains a film’s scalar metadata, nested ratings and financials, four arrays of ID/name pairs and source provenance. BSON decimal fields preserve precision and UTC dates support chronological comparisons. For Inception, a single indexed lookup by ID 27205 delivers a 2,107-byte document. Its arrays hold three genres, three companies, two countries and four languages. A profile request can present these groups separately without reconstructing them from a joined result. [Document specification](mongodb_document_model.md) · [Measured example](stage4e1_readonly_evidence.json)

The profile query below shows how the application retrieves this record with PyMongo. The `max_time_ms` setting bounds execution on the server.

```python
db.movies.find_one({"_id": Int64(27205)}, max_time_ms=2000)
```

The collection uses strict schema validation with rejection on error. The loader additionally verifies label resolution and distinct association IDs, properties that document shape alone cannot enforce. Four indexes serve the imported collection. One indexes identity. Three compound indexes cover rating/votes/ID, revenue/ID and embedded genre/date/ID. Embedding makes genre membership indexable. It also repeats names across movies, so a shared name correction would require coordinated updates. [Profile query](../app/profiles.py) · [Loader and publication results](stage3cb_mongodb_import_results.json) · [Retained indexes](../mongodb/indexes/README.md)

The project also implemented four standalone MongoDB discovery queries and five analytical pipelines. In the genre pipeline an initial match on genre and dates reduces the input before `$unwind`. A second match selects the requested element of each expanded array. Without it, an Action film could contribute its other genres to the result. These scripts provide comparative implementations of the relational workload. Flask serves its dashboards from MySQL. [Genre pipeline](../mongodb/aggregations/genre_trends.js) · [Aggregation validation](stage3db_mongodb_aggregation_results.json)

## 6. CRUD, transactions and synchronisation

A demo movie has four editable fields: title, release date, budget and vote average. The separate MySQL schema owns those values and a permanent revision registry. Create reserves a demo ID and checks for collisions with the imported catalogues. A restricted writer invokes a stored procedure that checks ownership and the expected revision. The movie mutation and registry change commit together. An exception rolls them back. A stale form cannot overwrite another user’s committed edit. Flask uses CSRF-protected POST forms and requires confirmation for deletion. [Deployed storage design](stage4d4_separate_demo.md) · [Stored procedures](../sql/proposals/stage4d4_separate_demo.sql)

After SQL commits, the synchroniser reads the committed state and writes or verifies the corresponding revision in MongoDB. A separate SQL acknowledgement records the confirmed revision. **The atomic boundary is the individual MySQL transaction.** The two databases commit independently, so a crash can leave an authoritative SQL change with a pending projection. Retrying the same revision verifies content already applied and can finish a missed acknowledgement. Ownership and revision checks prevent stale work from replacing newer content. A confirmed deletion removes the active row and preserves the ID and deletion revision in SQL and a Mongo tombstone. A later retry can still establish what happened to that ID. [Synchronisation protocol](stage4d2_demo_sync.md) · [Live revision evidence](stage4e2_final_verification.md)

## 7. SQL and NoSQL in the same workload

| Table 2. Design question | Relational result | Document result |
| --- | --- | --- |
| How are Inception’s credits retrieved? | Four independent junction-to-lookup joins recover each dimension without multiplying rows. | The four embedded arrays matched those joins in IDs and names. A single identity lookup supplies the profile. |
| Can both models produce the same ranking? | A bounded ordered SELECT applies the rating and vote predicates. A compound index supports the required order. | A filter, sort, projection and limit over nested fields returned the same 20 IDs and projected values in the same order. |
| Where is consistency enforced? | Keys and foreign keys protect shared lookup data. The demo procedure commits the row and revision together. | The validator enforces field structure and types. The loader validates imported relationships. Revision checks and acknowledgements protect the demo projection. |

The catalogue has 25 physical SQL indexes. Planner checks selected the title index for prefix discovery and the rating and revenue indexes for their corresponding rankings. Historical experiments measured index changes within each engine under different cache and timing conditions. They support workload-specific index choices. A cross-engine speed comparison would require equivalent queries, cache conditions and timing boundaries. [Technical comparison](sql_vs_nosql_comparison.md) · [Saved plans and query results](stage4e1_readonly_evidence.json)

## 8. Testing and results

| Table 3. Evidence and scope | Result and interpretation |
| --- | --- |
| Historical import validation | The publication audit records the complete Mongo import. The ETL and SQL import records establish the source population and association checks. |
| Live catalogue and UI, 17 November | Seven Inception prefix matches, the bounded Action filter and both rankings retained the reference values and order. Profiles preserved nulls and valid zeros. All five dashboards matched saved table cells and chart data. MySQL’s exact movie count and Mongo’s collection metadata count were both 1,499,494 before and after demo CRUD. |
| Live demo record | Create reached acknowledged revision 1. A transaction rolled back without exposing its intermediate update to another connection. Edit and idempotent retry ended at revision 2. Confirmed deletion reached revision 3 in both stores. The two earlier demo states and the sampled catalogue fingerprints were unchanged. |
| Automated and isolated testing | All 160 Python tests passed, including 123 application tests. The Node index checks and four native harnesses also passed. Disposable services exercised outages, competing acknowledgements, deadlocks and a lost COMMIT reply. Sampled desktop and mobile browser checks found no horizontal overflow, uncaught JavaScript errors or automated WCAG A/AA violations. |

The live run establishes that the integrated routes worked on the populated deployment. The controlled failures establish how individual recovery paths behaved under those injected conditions. They answer different reliability questions. [ETL results](../data/audit/etl_summary.md) · [SQL import validation](stage1cb_import_results.json) · [Mongo publication](stage3cb_mongodb_import_results.json) · [Final verification](stage4e2_final_verification.md)

## 9. Discussion and conclusion

The main analytical limitation comes from the source. In 2019, only 2,558 films had a known budget and 724 had known revenue. Those counts alone cannot identify how many had both, or establish a representative industry return. Similarly, country and language totals measure movie–label associations. A multinational film can contribute to several countries. Displaying coverage and naming the unit of analysis makes the measures interpretable. [Financial and association results](stage4e2_final_verification.md)

The operational cost of the second store is visible at startup and after a write. A stopped catalogue Mongo process leaves SQL search available while profiles return 503. A stopped demo projection can require an explicit retry after SQL commits. The deployment therefore suits a local demonstration with frozen imported data and a preflight check. A future catalogue refresh would need to coordinate new source IDs with permanently reserved demo IDs. A useful data-quality extension would review the flagged company rows against an authoritative identifier source before accepting additional links. [Recovery observations](live_integration_recovery.md) · [ID reservation design](stage4d4_separate_demo.md)

MovieDB’s central result is that the unit of storage can follow the unit of work. Normalised links support counts and constraints across films. Embedded documents preserve one film’s context for reading. Across the boundary, durable revisions make disagreement observable and recoverable. The ability to explain a count, reproduce a ranking and recover a committed edit provides stronger evidence of correctness than a successful page load alone.

## References

- **Dataset publication.** Asaniczka, *Full TMDB Movies Dataset 2024 (1M Movies)*, Kaggle. The exact project snapshot and input fingerprint are recorded separately. [Publisher page](https://www.kaggle.com/datasets/asaniczka/tmdb-movies-dataset-2023-930k-movies) · [Local snapshot record](../dataset_inspection_report.md)
- **Internal implementation and evidence.** MovieDB Group 16, 2026. The linked SQL definitions, MongoDB scripts, ETL audit and validation reports are the primary sources for the implementation and numerical results. [ETL](../README_ETL.md) · [Database comparison](sql_vs_nosql_comparison.md) · [Read-only evidence](stage4e1_readonly_evidence.json) · [Integration verification](stage4e2_final_verification.md)
- **Assessment requirements.** Singapore Institute of Technology, *INF2003 Database Systems Group Project Description*, §§3–4, “Final report” and “Assessment Criteria”. Course brief supplied via XSite.

## Editorial handoff — remove before submission

The course brief specifies Calibri (Body) 12 and a maximum of ten body pages. The cover, references and appendix are excluded. The repository contains no official final-report template. Transfer the draft to the XSite template, render the figures and check the exported PDF pagination.

| Proposed body pages | Material and visual |
| --- | --- |
| 1–2 | Objectives and dataset preparation, including Table 1 |
| 3 | Architecture and Figure 1 |
| 4–5 | Relational design, Figure 2 and representative SQL |
| 6 | Document model, validator and aggregation example |
| 7 | CRUD transaction and recovery sequence |
| 8 | SQL/NoSQL comparison and Table 2 |
| 9 | Results and Table 3 |
| 10 | Discussion, limitations and conclusion |

**Optional screenshot caption.** “An Inception search result opens TMDB 27205; the profile shows the film’s three genres and four spoken languages.” Use a paired crop from the verified application near the comparison if space permits. A second candidate is the demo detail showing the SQL and acknowledged Mongo deletion revisions side by side. Essential findings are already in the body.

Confirm cover details and any individual contribution statements with the team. For final delivery the brief calls for a PDF and one source archive containing the data, code and manual. Check that the archive includes the project data held outside Git and excludes private credentials. System libraries may be omitted. If the archive exceeds the LMS limit of 2 GB, the brief permits a GitHub link with access granted to the markers.

The brief also requires slides and an MP4 of at most ten minutes with each member identified and presenting. The required presentation order is background/data, relational implementation, NoSQL implementation/comparison, then optional performance analysis. The report and implementation carry 25% and 40% of project assessment respectively. The brief schedules the XSite group submission for 29 November 2026 at 11:30 pm.
