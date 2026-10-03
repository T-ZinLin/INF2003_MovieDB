# TMDB ETL preparation summary

Source: `TMDB_movie_dataset_v11.csv`. Review date: **2026-09-23**. Source SHA-256 unchanged: `e3e1f3239facab5e00a28d680b97efbcc696aa7a58a40ba7640b0848baaf20f8`.

## Counts

| Metric | Count |
| --- | ---: |
| budget_zeros_to_null | 1,411,281 |
| company_links_excluded_ambiguous | 735 |
| company_rows_ambiguous | 596 |
| company_rows_heuristic | 2,877 |
| company_rows_requiring_review | 596 |
| company_rows_safe | 625,871 |
| conflicting_duplicate_ids | 977 |
| countries | 250 |
| distinct_valid_movie_ids | 1,499,519 |
| duplicate_ids | 1,017 |
| duplicate_records_resolved | 1,364 |
| fields_with_outer_whitespace | 2,003 |
| final_movies | 1,499,494 |
| genres | 19 |
| identical_duplicate_extra_rows | 384 |
| identical_only_duplicate_ids | 40 |
| languages | 186 |
| movie_companies | 887,215 |
| movie_countries | 828,652 |
| movie_genres | 1,258,628 |
| movie_languages | 873,795 |
| movies_with_validation_flags | 5,501 |
| production_companies | 196,374 |
| raw_rows | 1,500,883 |
| rejected_invalid_id | 0 |
| rejected_missing_title | 25 |
| rejected_movies | 25 |
| revenue_zeros_to_null | 1,474,045 |
| runtime_zeros_to_null | 474,736 |
| validation_flags | 5,622 |

Duplicate records resolved means extra occurrences beyond one selected row per valid ID. Rejected movies are selected records with unusable titles, plus any raw records with invalid IDs. Exact duplicate extras are a subset of resolved duplicates, not an additional subtraction.

Reconciliation: 1,500,883 raw − 1,364 duplicate extras − 25 rejected = 1,499,494 final movies.

## Validation flags

| Issue | Count |
| --- | ---: |
| company_parsing_review | 596 |
| control_character | 1 |
| extreme_budget | 17 |
| extreme_revenue | 7 |
| extreme_runtime | 831 |
| future_release | 1,896 |
| negative_revenue | 1 |
| negative_runtime | 1 |
| positive_rating_without_votes | 593 |
| possible_mojibake | 320 |
| repeated_labels_removed | 167 |
| replacement_character | 47 |
| suspicious_country_list | 36 |
| suspicious_title | 143 |
| unusually_early_release | 96 |
| zero_rating_with_votes | 870 |

Counts are issue rows, not distinct movies. Multiple company reasons share one `company_parsing_review` flag per movie. Only retained winning movies are scalar-validated; discarded duplicates remain traceable through duplicate_resolution.csv.

## Verification

```json
{
  "movie_id_unique": true,
  "movie_count": 1499494,
  "movie_genres": {
    "unique_pairs": 1258628,
    "movie_fk_valid": true,
    "lookup_fk_valid": true
  },
  "movie_companies": {
    "unique_pairs": 887215,
    "movie_fk_valid": true,
    "lookup_fk_valid": true
  },
  "movie_countries": {
    "unique_pairs": 828652,
    "movie_fk_valid": true,
    "lookup_fk_valid": true
  },
  "movie_languages": {
    "unique_pairs": 873795,
    "movie_fk_valid": true,
    "lookup_fk_valid": true
  },
  "nosql_matches_movie_ids": true,
  "company_parsing": {
    "provenance_reproduces_parser": true,
    "normalized_links_match_safe_and_heuristic": true,
    "ambiguous_links_excluded": true,
    "status_audit_subsets_valid": true,
    "nonempty_company_rows_audited": 629344
  }
}
```

All saved movies have unique positive movie_id values; junction pairs are unique; every junction movie and lookup reference exists; the NoSQL source has exactly the same movie IDs.

## Assumptions and unresolved decisions

- Completeness: 23 equally weighted fields excluding id; nonempty usable scalar values score 1. Financial/runtime zeros and invalid scalars score 0. False, zero votes, zero ratings and zero popularity are valid populated values. Nonempty list fields each score once.
- Choose highest completeness, then vote_count, then popularity, then earliest source data row. Source order is not a timestamp. Resolve duplicates before rejecting unusable titles.
- Budget/revenue/runtime zeros become analytical nulls. Negative or malformed scalar values become null and receive flags. Ratings/votes/popularity retain valid zeros.
- Company fields are SAFE (ordinary names/lists), HEURISTIC (documented suffix/enclosure repairs or exact-label deduplication), or AMBIGUOUS (unresolved boundaries/fragments). Only SAFE and HEURISTIC labels enter normalized company outputs. Review contains AMBIGUOUS rows only; all nonempty selected fields have provenance in company_parsing_audit.csv. HEURISTIC rows also appear in company_parsing_heuristic.csv. Case differences never merge.
- Company status counts cover retained, selected movies with nonempty company fields. Excluded company links count distinct provisional candidate labels on AMBIGUOUS rows; they are not a claim about the true number of companies hidden in ambiguous text. The entire ambiguous row is withheld from the normalized junction. SAFE is confidence in parsing the observed syntax, not externally verified company identity.
- Country and language entries are labels, not verified ISO identities. Historical names and semicolon-containing language names are preserved. Original-language codes remain separate.
- Review spam-like titles, extreme values, old/future dates and encoding flags before deciding on further exclusions. Flagged movies remain in this output.
- Persistent lookup_id_registry.json preserves IDs on later runs. New labels receive new IDs; no longer used labels remain reserved in the registry but are omitted from active lookup CSVs.
- CSV null is an empty field; downstream readers must disable automatic NA-token inference and apply explicit types. Raw-preservation columns keep source text; keywords receive outer whitespace cleanup only.
- No MySQL tables, MongoDB collections, frontend or ML artifacts were created.

See README_ETL.md for thresholds, parser limitations, commands and file schemas.
