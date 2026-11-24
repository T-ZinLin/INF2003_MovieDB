-- Current application query: highest_revenue_movies.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @result_limit = 20;

PREPARE highest_revenue_movies FROM '
SELECT m.movie_id, m.title, m.release_date,
       m.budget, m.revenue, m.vote_average, m.poster_path
FROM Movie AS m
WHERE m.revenue > 0
  AND m.vote_count >= 1000 AND m.release_date <= ''2026-11-24''
ORDER BY m.revenue DESC, m.movie_id DESC
LIMIT ?';

EXECUTE highest_revenue_movies USING @result_limit;
DEALLOCATE PREPARE highest_revenue_movies;
