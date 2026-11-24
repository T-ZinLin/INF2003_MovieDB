-- Current application query: genre_trends.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @genre_name = 'Action';
SET @year_start = 2010;
SET @year_end_exclusive = 2021;
SET @result_limit = 20;

PREPARE genre_trends FROM '
WITH catalogue_candidates AS (
    SELECT DISTINCT movie_id
    FROM Movie FORCE INDEX (idx_movie_rating_votes_id)
    WHERE vote_count >= 1000
)

SELECT /*+ MAX_EXECUTION_TIME(10000) JOIN_ORDER(eligible, m, mg, g) */
       g.genre_id, g.name AS genre_name, YEAR(m.release_date) AS release_year,
       COUNT(*) AS movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(m.vote_average) AS rated_movie_count,
       AVG(m.vote_average) AS avg_rating
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
JOIN catalogue_candidates AS eligible ON eligible.movie_id = m.movie_id
WHERE g.name = ? AND YEAR(m.release_date) >= ? AND YEAR(m.release_date) < ?
  AND m.vote_count >= 1000 AND m.release_date <= ''2026-11-24''
GROUP BY g.genre_id, g.name, YEAR(m.release_date)
ORDER BY release_year ASC, g.genre_id ASC
LIMIT ?';

EXECUTE genre_trends USING @genre_name, @year_start, @year_end_exclusive, @result_limit;
DEALLOCATE PREPARE genre_trends;
