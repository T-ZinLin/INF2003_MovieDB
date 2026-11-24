-- Current application query: movie_title_prefix.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @title_prefix = 'Star';
SET @title_pattern = CONCAT(REPLACE(REPLACE(REPLACE(@title_prefix, '=', '=='), '%', '=%'), '_', '=_'), '%');
SET @result_limit = 20;

PREPARE movie_title_prefix FROM '
SELECT /*+ MAX_EXECUTION_TIME(2000) */
       m.movie_id, m.title, m.release_date,
       m.vote_average, m.vote_count, m.popularity, m.poster_path
FROM Movie AS m
WHERE m.title LIKE ? ESCAPE ''=''
  AND m.vote_count >= 1000 AND m.release_date <= ''2026-11-24''
ORDER BY m.title ASC, m.movie_id ASC
LIMIT ?';

EXECUTE movie_title_prefix USING @title_pattern, @result_limit;
DEALLOCATE PREPARE movie_title_prefix;
