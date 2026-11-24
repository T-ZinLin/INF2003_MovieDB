-- Stage 2A: highest TMDB ratings with a minimum number of votes.
-- Run this entire script in one MySQL 8.4 session (UTF-8 connection).
USE `movie_industry_db`;

-- Example inputs: top 20 with at least 100 votes; 0.000 includes every known
-- valid rating. Increase the optional rating floor to narrow results.
-- Future application: validate a rating in [0,10], a positive integer vote
-- threshold and a positive, bounded integer limit; bind all values.
SET @minimum_vote_average = 0.000;
SET @minimum_vote_count = 100;
SET @result_limit = 20;

-- Comparisons exclude NULL ratings/counts. Return the stored DECIMAL values
-- without rounding, floating-point casts or a synthetic weighted formula.
-- Future Python: reuse this SELECT with driver placeholders in the same order.
PREPARE top_rated_movies FROM '
SELECT m.movie_id, m.title, m.release_date,
       m.vote_average, m.vote_count, m.popularity, m.poster_path
FROM Movie AS m
WHERE m.vote_average >= ?
  AND m.vote_count >= ?
ORDER BY m.vote_average DESC, m.vote_count DESC, m.movie_id ASC
LIMIT ?';

EXECUTE top_rated_movies
    USING @minimum_vote_average, @minimum_vote_count, @result_limit;
DEALLOCATE PREPARE top_rated_movies;
