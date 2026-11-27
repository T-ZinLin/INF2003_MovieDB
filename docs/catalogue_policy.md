# Curated catalogue policy and historical analytics scope

> **Analytics superseded:** the current five dashboards use the separate [broader industry analytics policy](analytics_policy.md). The analytics queries, figures and timings below document the earlier curated rollout. Discovery, profiles and rankings still use the curated rules.

Implemented and verified on 25 November 2026. The analysis cutoff remains fixed at
**24 November 2026** so the results do not change simply because time passes.

| Area | Minimum rating votes | Release-date rule |
| --- | ---: | --- |
| Search, genre/date filters, profiles, Highest Revenue and all five analytics reports | 1,000 | Known date on or before 24 November 2026 |
| Top Rated | 10,000 | Same cutoff; also requires a known nonnegative rating |
| Separate demo CRUD records | Not applicable | Existing demo validation applies |

There is no adult-content filter. Unknown vote counts and unknown release dates
do not qualify. These rules select widely rated, released films; they do not
establish artistic quality or eliminate every inaccurate source record. Older
and popular films are more likely to qualify, so results describe this selected
population rather than the entire film industry. Future dates can be legitimate
upcoming releases and are retained in the source stores.

## Storage and query behaviour

No imported movies, associations or MongoDB documents are deleted or rewritten.
The original 1,499,494-movie dataset and five full-snapshot SQL views are retained.
No schema, index, credentials or grants changed.

`app/catalogue.py` defines the shared vote thresholds and cutoff. SQL filters are
applied before sorting, limiting and aggregation. MongoDB profile lookups apply
the same base policy, including direct URLs. MongoDB uses an exclusive UTC bound
of 25 November to include the whole cutoff day, matching SQL DATE semantics.
A missing or excluded profile returns 404 without displaying its images.

The original aggregate views cannot be filtered by individual movie votes after
aggregation. Current analytics instead aggregate eligible base-table records.
They preserve the original handling of NULL amounts, decimal arithmetic,
positive financial pairs, unweighted ROI and multiple label associations.
Rating averages use known ratings within the 1,000-vote population. Company,
country and language rankings select their top five *after* filtering; labels
without eligible movies are omitted. Undated counts are consequently zero.

Analytics materialise candidate IDs using the existing covering
`idx_movie_rating_votes_id` index, then fetch the qualifying movie rows. Explicit
join-order hints prevent the optimiser from starting with all association rows.
The initial country query reached its ten-second limit; the verified query
finished in approximately 0.70 seconds on this host. These observations are
single-run timings, not general performance guarantees.

All nine scripts in `sql/queries` now match the current application workload.
Earlier Stage 2/4E plans, MongoDB comparison pipelines, timings and counts remain
historical evidence for their original workload, not evidence of equivalence or
performance for these revised queries. Re-run a comparison with identical
eligibility rules before claiming a new SQL-versus-NoSQL benchmark.

## Verified current snapshot

| Check | Observed result |
| --- | --- |
| Eligible catalogue | 3,940 movies |
| Eligible Top Rated population | 271 movies |
| Inception prefix search | One match: TMDB 27205 |
| First Top Rated film | The Godfather, TMDB 238; 18,677 votes |
| Action releases in 2019 | 42 eligible movies |
| Leading production company | Warner Bros. Pictures; 360 eligible associations |
| Leading production country | United States of America; 3,427 eligible associations |
| Leading spoken language | English; 3,666 eligible associations |

The homepage distinguishes these static filtered counts from the original
imported dataset statistics. Refresh the counts and evidence if the source
snapshot or eligibility constants change. Some films belong to several groups;
group counts must not be summed to infer a unique-movie total.

## Validation and reproduction

The unit suite ran 167 tests: **166 passed, one opt-in live sample skipped**.
New boundary fixtures cover 999/1,000 and 9,999/10,000 votes, missing votes,
missing dates, the cutoff day, the following day and future releases. They check
that excluded films cannot affect limits, top-label selection or financial and
genre aggregates. An adult-flagged qualifying fixture is deliberately retained.
Existing demo tests continue to pass. Browser checks covered 11 live-rendered pages at 1440, 390 and 320 pixels, with no page overflow or JavaScript errors; automated accessibility scans at desktop and mobile widths reported no violations.

The read-only live verifier exercised 15 rendered pages, all five analytics
reports, both ranking lists, search, genre/date filtering and MongoDB profiles.
It confirmed that low-vote, future and undated IDs existed in both stores but
returned 404 through the application. It captured EXPLAIN plans for all nine
queries. [Live verification and plans](catalogue_policy_verification.json)

From the repository root, with the existing database services running:

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
& '.\.venv\Scripts\python.exe' tests/verify_catalogue_policy.py --output-dir "$env:TEMP\moviedb-policy-verification"
```

The verifier writes HTML/JSON evidence to its output directory and performs only
database reads. Restart Flask after updating the code. Retake presentation stills
and use the updated manual/script; older screenshots showing seven Inception
matches or 1,497 Action releases belong to the unfiltered workload.
