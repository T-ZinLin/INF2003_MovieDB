-- Current application query: movies_by_genre_date.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @genre_id = (SELECT genre_id FROM Genre WHERE name = 'Action');
SET @release_start = '2010-01-01';
SET @release_end_exclusive = '2021-01-01';
SET @result_limit = 20;

PREPARE movies_by_genre_date FROM '
SELECT /*+ MAX_EXECUTION_TIME(5000) */
       m.movie_id, m.title, g.name AS genre, m.release_date,
       m.vote_average, m.popularity, m.vote_count, m.poster_path
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
WHERE g.genre_id = ?
  AND m.vote_count >= 1000 AND m.release_date <= ''2026-11-24''
 AND m.release_date >= ?
 AND m.release_date < ?
 ORDER BY m.release_date DESC, m.movie_id DESC LIMIT ?';

EXECUTE movies_by_genre_date USING @genre_id, @release_start, @release_end_exclusive, @result_limit;
DEALLOCATE PREPARE movies_by_genre_date;
