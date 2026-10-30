-- Stage 2B example: movie associations by production-country label, all dates.
-- Requires sql/views/analytics_views.sql. Multinational movies appear in each
-- linked group; these counts are not disjoint market shares or headquarters.
USE `movie_industry_db`;

SET @result_limit = 5;

PREPARE production_country_analysis FROM '
SELECT country_id, country_name, movie_count, dated_movie_count,
       undated_movie_count, popularity_known_movie_count, avg_popularity
FROM v_country_analytics
ORDER BY movie_count DESC, country_id ASC
LIMIT ?';

EXECUTE production_country_analysis USING @result_limit;
DEALLOCATE PREPARE production_country_analysis;
