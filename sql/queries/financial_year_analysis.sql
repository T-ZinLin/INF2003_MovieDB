-- Stage 2B example: reported financial coverage and comparisons by release year.
-- Requires sql/views/analytics_views.sql. Amounts have unspecified currency;
-- outliers remain and revenue-minus-budget is not verified net profit.
USE `movie_industry_db`;

-- Example inputs: 2018 through 2020 inclusive. NULL-year rows remain in the view;
-- use release_year IS NULL separately to examine undated financial records.
SET @year_start = 2018;
SET @year_end_exclusive = 2021;
SET @result_limit = 20;

PREPARE financial_year_analysis FROM '
SELECT release_year, movie_count,
       budget_known_movie_count, budget_missing_movie_count,
       revenue_known_movie_count, revenue_missing_movie_count,
       avg_reported_budget, total_reported_budget,
       avg_reported_revenue, total_reported_revenue,
       positive_pair_movie_count,
       paired_total_reported_budget, paired_total_reported_revenue,
       avg_reported_revenue_minus_budget, total_reported_revenue_minus_budget,
       avg_reported_roi_ratio
FROM v_financial_year_analytics
WHERE release_year >= ? AND release_year < ?
ORDER BY release_year ASC
LIMIT ?';

EXECUTE financial_year_analysis
    USING @year_start, @year_end_exclusive, @result_limit;
DEALLOCATE PREPARE financial_year_analysis;
