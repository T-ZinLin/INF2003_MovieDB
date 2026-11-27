-- Broader industry analytics: source status Released; dates 1888-01-01 through 2026-11-24.
-- No base vote minimum or adult exclusion. Rating metrics require 1,000+ votes.
-- See docs/analytics_policy.md. Original tables and views remain unchanged.
USE `movie_industry_db`;
SET @genre_name = 'Action';
SET @release_start = '2010-01-01';
SET @release_end_exclusive = '2021-01-01';
SET @result_limit = 20;

PREPARE genre_trends FROM '
SELECT /*+ MAX_EXECUTION_TIME(10000) */
       g.genre_id, g.name AS genre_name, YEAR(m.release_date) AS release_year,
       COUNT(*) AS movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= 1000 THEN m.vote_average END) AS rated_movie_count,
       AVG(CASE WHEN m.vote_count >= 1000 THEN m.vote_average END) AS avg_rating
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
WHERE g.name = ? AND m.release_date >= ? AND m.release_date < ?
  AND m.status = ''Released'' AND m.release_date >= ''1888-01-01'' AND m.release_date <= ''2026-11-24''
GROUP BY g.genre_id, g.name, YEAR(m.release_date)
ORDER BY release_year ASC, g.genre_id ASC
LIMIT ?';

EXECUTE genre_trends USING @genre_name, @release_start, @release_end_exclusive, @result_limit;
DEALLOCATE PREPARE genre_trends;
