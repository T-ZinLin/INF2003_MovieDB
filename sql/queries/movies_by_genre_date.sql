-- Stage 2A: one genre and a half-open release-date interval.
-- Run this entire script in one MySQL 8.4 session (UTF-8 connection).
USE `movie_industry_db`;

-- Example inputs: Action, 2010 through 2020 inclusive.
-- Genre labels retain the existing case-sensitive utf8mb4_bin identity.
-- Future application: validate real dates with start < end, and a positive,
-- bounded integer limit; bind all values rather than interpolating SQL.
SET @genre_name = 'Action';
SET @release_start = '2010-01-01';
SET @release_end_exclusive = '2021-01-01';
SET @result_limit = 20;

-- Unique Genre.name and the junction composite PK give at most one match per
-- movie for this genre: DISTINCT is unnecessary. Comparisons exclude NULL dates.
-- Future Python: reuse this SELECT with driver placeholders in the same order.
-- To inspect the plan, prefix SELECT inside this string with EXPLAIN.
PREPARE movies_by_genre_date FROM '
SELECT m.movie_id, m.title, g.name AS genre, m.release_date,
       m.vote_average, m.popularity, m.poster_path
FROM Genre AS g
JOIN Movie_Genre AS mg ON mg.genre_id = g.genre_id
JOIN Movie AS m ON m.movie_id = mg.movie_id
WHERE g.name = ?
  AND m.release_date >= ?
  AND m.release_date < ?
ORDER BY m.release_date DESC, m.movie_id DESC
LIMIT ?';

EXECUTE movies_by_genre_date
    USING @genre_name, @release_start, @release_end_exclusive, @result_limit;
DEALLOCATE PREPARE movies_by_genre_date;
