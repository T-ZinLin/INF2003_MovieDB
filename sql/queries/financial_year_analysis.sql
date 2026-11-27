-- Broader industry analytics: source status Released; dates 1888-01-01 through 2026-11-24.
-- No base vote minimum or adult exclusion. Rating metrics require 1,000+ votes.
-- See docs/analytics_policy.md. Original tables and views remain unchanged.
USE `movie_industry_db`;
SET @release_start = '2018-01-01';
SET @release_end_exclusive = '2021-01-01';
SET @result_limit = 20;

PREPARE financial_year_analysis FROM '
WITH financial_base AS (
SELECT m.movie_id, YEAR(m.release_date) AS release_year, m.budget, m.revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.budget AS DECIMAL(20,0)) END AS paired_budget,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0)) END AS paired_revenue,
           CASE WHEN m.budget > 0 AND m.revenue > 0
                THEN CAST(m.revenue AS DECIMAL(20,0))
                   - CAST(m.budget AS DECIMAL(20,0)) END AS reported_difference
    FROM Movie AS m
    WHERE m.status = ''Released'' AND m.release_date >= ''1888-01-01'' AND m.release_date <= ''2026-11-24'' AND m.release_date >= ? AND m.release_date < ?
), annual AS (

SELECT /*+ NO_MERGE(f) */ f.release_year,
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
FROM financial_base AS f
GROUP BY f.release_year
), ranked_pairs AS (
    SELECT /*+ NO_MERGE(f) */ f.release_year,
           CAST(f.reported_difference AS DECIMAL(40,12)) / NULLIF(f.paired_budget, 0) AS roi_ratio,
           ROW_NUMBER() OVER (PARTITION BY f.release_year ORDER BY
               CAST(f.reported_difference AS DECIMAL(40,12)) / NULLIF(f.paired_budget, 0), f.movie_id) AS pair_position,
           COUNT(*) OVER (PARTITION BY f.release_year) AS pair_count
    FROM financial_base AS f
    WHERE f.reported_difference IS NOT NULL
), medians AS (
    SELECT release_year, AVG(roi_ratio) AS median_reported_roi_ratio
    FROM ranked_pairs
    WHERE pair_position IN (FLOOR((pair_count + 1) / 2), FLOOR((pair_count + 2) / 2))
    GROUP BY release_year
)
SELECT /*+ MAX_EXECUTION_TIME(10000) */ annual.*, medians.median_reported_roi_ratio
FROM annual LEFT JOIN medians ON medians.release_year = annual.release_year
ORDER BY annual.release_year ASC
LIMIT ?';

EXECUTE financial_year_analysis USING @release_start, @release_end_exclusive, @result_limit;
DEALLOCATE PREPARE financial_year_analysis;
