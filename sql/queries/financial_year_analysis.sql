-- Current application query: financial_year_analysis.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @year_start = 2018;
SET @year_end_exclusive = 2021;
SET @result_limit = 20;

PREPARE financial_year_analysis FROM '
WITH catalogue_candidates AS (
    SELECT DISTINCT movie_id
    FROM Movie FORCE INDEX (idx_movie_rating_votes_id)
    WHERE vote_count >= 1000
)

SELECT /*+ MAX_EXECUTION_TIME(10000) */ f.release_year,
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
    FROM catalogue_candidates AS eligible
JOIN Movie AS m ON m.movie_id = eligible.movie_id
    WHERE m.vote_count >= 1000 AND m.release_date <= ''2026-11-24'' AND YEAR(m.release_date) >= ? AND YEAR(m.release_date) < ?
) AS f
GROUP BY f.release_year
ORDER BY f.release_year ASC
LIMIT ?';

EXECUTE financial_year_analysis USING @year_start, @year_end_exclusive, @result_limit;
DEALLOCATE PREPARE financial_year_analysis;
