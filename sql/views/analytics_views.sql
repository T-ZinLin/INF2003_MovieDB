-- Stage 2B: five reusable analytics views for MySQL 8.4.
-- Deploy once against the populated database. CREATE deliberately fails on an
-- existing name; inspect a partial deployment before retrying (DDL commits).
-- No account-specific DEFINER, base-table changes or indexes are introduced.
-- SQL SECURITY INVOKER requires callers to have access to the underlying tables.
USE `movie_industry_db`;

-- Shared interpretation:
-- * Rating averages are unweighted means of non-NULL TMDB ratings for movies
--   with vote_count >= 100. The _min100 suffix makes this fixed view policy
--   explicit; views cannot accept a runtime threshold parameter.
-- * AVG ignores NULLs; accompanying counts expose the contributing population.
-- * No genre/company/country/language junctions are joined to each other.
--   Each composite junction PK guarantees one association per movie and label.
-- * A movie can contribute to multiple labels. Do not sum label counts to
--   derive the number of distinct movies in the dataset.
-- * Year NULL means unknown release date, never year zero or the current year.
--   All known years, including historical/future dates and outliers, remain.
-- * Presentation filters, ordering and limits belong in the example queries.

-- A. One row per associated genre and release year (including a NULL year).
CREATE SQL SECURITY INVOKER VIEW `v_genre_year_analytics` AS
SELECT g.genre_id, g.name AS genre_name, YEAR(m.release_date) AS release_year,
       COUNT(*) AS movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS rated_movie_count_min100,
       AVG(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS avg_rating_min100
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
GROUP BY g.genre_id, g.name, YEAR(m.release_date);

-- B. One row per source-derived company label, including an unlinked label.
-- These are not verified real-world entities; SAFE/HEURISTIC links are retained
-- and AMBIGUOUS company fields were excluded by ETL. Activity dates describe
-- associated movie releases, not company founding/closure or operating dates.
CREATE SQL SECURITY INVOKER VIEW `v_company_analytics` AS
SELECT c.company_id, c.name AS company_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       MIN(m.release_date) AS first_release_date,
       MAX(m.release_date) AS latest_release_date,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS rated_movie_count_min100,
       AVG(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS avg_rating_min100
FROM Production_Company AS c
LEFT JOIN Movie_Company AS mc ON mc.company_id = c.company_id
LEFT JOIN Movie AS m ON m.movie_id = mc.movie_id
GROUP BY c.company_id, c.name;

-- C. One row per release year, including an undated bucket.
-- Known = non-NULL. ETL converted unknown financial zeros to NULL. AVG/SUM
-- remain NULL for an entirely unknown cohort; no COALESCE-to-zero is applied.
-- All reported values/outliers remain; currency and cross-movie comparability
-- are unverified. Totals are dataset summaries, not audited industry earnings.
-- Independent budget/revenue totals cover different populations: use paired
-- totals for comparisons. Revenue-minus-budget is NOT verified net profit.
-- ROI is the unweighted mean of (revenue-budget)/budget for positive pairs,
-- expressed as a ratio (0.10 = 10%), not the ratio of independent annual totals.
-- Cast unsigned amounts to signed DECIMAL BEFORE subtraction, preserving losses
-- and the full BIGINT UNSIGNED range. Division remains decimal, not floating point.
CREATE SQL SECURITY INVOKER VIEW `v_financial_year_analytics` AS
SELECT f.release_year,
       COUNT(*) AS movie_count,
       COUNT(f.budget) AS budget_known_movie_count,
       COUNT(*) - COUNT(f.budget) AS budget_missing_movie_count,
       COUNT(f.revenue) AS revenue_known_movie_count,
       COUNT(*) - COUNT(f.revenue) AS revenue_missing_movie_count,
       AVG(f.budget) AS avg_reported_budget,
       SUM(f.budget) AS total_reported_budget,
       AVG(f.revenue) AS avg_reported_revenue,
       SUM(f.revenue) AS total_reported_revenue,
       COUNT(f.reported_difference) AS positive_pair_movie_count,
       SUM(f.paired_budget) AS paired_total_reported_budget,
       SUM(f.paired_revenue) AS paired_total_reported_revenue,
       AVG(f.reported_difference) AS avg_reported_revenue_minus_budget,
       SUM(f.reported_difference) AS total_reported_revenue_minus_budget,
       AVG(CAST(f.reported_difference AS DECIMAL(40,12))
           / NULLIF(f.paired_budget, 0)) AS avg_reported_roi_ratio
FROM (
    SELECT YEAR(m.release_date) AS release_year, m.budget, m.revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.budget AS DECIMAL(20,0)) END AS paired_budget,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0)) END AS paired_revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0))
                   - CAST(m.budget AS DECIMAL(20,0)) END AS reported_difference
    FROM Movie AS m
) AS f
GROUP BY f.release_year;

-- D. One row per production-country source label, including unlinked labels.
-- Multinational movies contribute once to EACH associated country, without
-- fractional allocation. This says nothing about company headquarters.
CREATE SQL SECURITY INVOKER VIEW `v_country_analytics` AS
SELECT c.country_id, c.name AS country_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity
FROM Country AS c
LEFT JOIN Movie_Country AS mc ON mc.country_id = c.country_id
LEFT JOIN Movie AS m ON m.movie_id = mc.movie_id
GROUP BY c.country_id, c.name;

-- E. One row per spoken-language source label, including unlinked labels.
-- Multilingual movies contribute once to each linked label. There is no join
-- or inferred mapping to Movie.original_language (a separate language code).
CREATE SQL SECURITY INVOKER VIEW `v_spoken_language_analytics` AS
SELECT l.language_id, l.name AS spoken_language_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity
FROM Language AS l
LEFT JOIN Movie_Language AS ml ON ml.language_id = l.language_id
LEFT JOIN Movie AS m ON m.movie_id = ml.movie_id
GROUP BY l.language_id, l.name;
