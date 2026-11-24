-- Current application query: top_rated_movies.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @minimum_vote_average = 0.000;
SET @minimum_vote_count = 10000;
SET @result_limit = 20;

PREPARE top_rated_movies FROM '
SELECT m.movie_id, m.title, m.release_date,
       m.vote_average, m.vote_count, m.popularity, m.poster_path
FROM Movie AS m
WHERE m.vote_average >= ?
  AND m.vote_count >= ?
  AND m.vote_count >= 1000 AND m.release_date <= ''2026-11-24''
ORDER BY m.vote_average DESC, m.vote_count DESC, m.movie_id ASC
LIMIT ?';

EXECUTE top_rated_movies USING @minimum_vote_average, @minimum_vote_count, @result_limit;
DEALLOCATE PREPARE top_rated_movies;
