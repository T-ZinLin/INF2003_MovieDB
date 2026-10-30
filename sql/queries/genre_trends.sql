-- Stage 2B example: genre trends across selected years.
-- Requires sql/views/analytics_views.sql. Run in one MySQL 8.4 session.
USE `movie_industry_db`;

-- Example inputs: Action, 2010 through 2020 inclusive. Genre case is significant.
SET @genre_name = 'Action';
SET @year_start = 2010;
SET @year_end_exclusive = 2021;
SET @result_limit = 20;

-- This year-range presentation excludes the NULL-year bucket deliberately.
-- To inspect undated movies, query the view with release_year IS NULL.
-- Do not average the yearly averages to obtain a period-wide rating: weight
-- by rated_movie_count_min100 (or aggregate the eligible source movies).
PREPARE genre_trends FROM '
SELECT genre_id, genre_name, release_year, movie_count,
       popularity_known_movie_count, avg_popularity,
       rated_movie_count_min100, avg_rating_min100
FROM v_genre_year_analytics
WHERE genre_name = ? AND release_year >= ? AND release_year < ?
ORDER BY release_year ASC, genre_id ASC
LIMIT ?';

EXECUTE genre_trends
    USING @genre_name, @year_start, @year_end_exclusive, @result_limit;
DEALLOCATE PREPARE genre_trends;
