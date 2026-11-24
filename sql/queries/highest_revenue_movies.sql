-- Stage 2A: highest reported positive revenues; currency is unspecified.
-- Run this entire script in one MySQL 8.4 session (UTF-8 connection).
USE `movie_industry_db`;

-- Example input. Future application: require a positive, bounded integer limit
-- and bind it through the driver rather than interpolating SQL.
SET @result_limit = 20;

-- > 0 excludes both NULL and nonpositive revenues. Budget remains nullable:
-- unknown finances are not converted to zero or used to exclude a known revenue.
-- Both descending keys allow a backward scan of the existing revenue index
-- (InnoDB secondary entries also contain the primary key).
-- Future Python: reuse this SELECT with a driver placeholder for the limit.
PREPARE highest_revenue_movies FROM '
SELECT m.movie_id, m.title, m.release_date,
       m.budget, m.revenue, m.vote_average, m.poster_path
FROM Movie AS m
WHERE m.revenue > 0
ORDER BY m.revenue DESC, m.movie_id DESC
LIMIT ?';

EXECUTE highest_revenue_movies USING @result_limit;
DEALLOCATE PREPARE highest_revenue_movies;
