-- Stage 2B example: movie associations by spoken-language label, all dates.
-- Requires sql/views/analytics_views.sql. Multilingual movies appear in each
-- linked group. Names are not mapped to Movie.original_language codes.
USE `movie_industry_db`;

SET @result_limit = 5;

PREPARE spoken_language_analysis FROM '
SELECT language_id, spoken_language_name, movie_count, dated_movie_count,
       undated_movie_count, popularity_known_movie_count, avg_popularity
FROM v_spoken_language_analytics
ORDER BY movie_count DESC, language_id ASC
LIMIT ?';

EXECUTE spoken_language_analysis USING @result_limit;
DEALLOCATE PREPARE spoken_language_analysis;
