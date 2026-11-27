-- Broader industry analytics: source status Released; dates 1888-01-01 through 2026-11-24.
-- No base vote minimum or adult exclusion. Rating metrics require 1,000+ votes.
-- See docs/analytics_policy.md. Original tables and views remain unchanged.
USE `movie_industry_db`;
SET @minimum_movie_count = 1;
SET @result_limit = 5;

PREPARE company_comparisons FROM '
SELECT /*+ MAX_EXECUTION_TIME(10000) */ c.company_id, c.name AS company_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       MIN(m.release_date) AS first_release_date,
       MAX(m.release_date) AS latest_release_date,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= 1000 THEN m.vote_average END) AS rated_movie_count,
       AVG(CASE WHEN m.vote_count >= 1000 THEN m.vote_average END) AS avg_rating
FROM (
    SELECT links.company_id, COUNT(*) AS movie_count
    FROM Movie AS source USE INDEX (idx_movie_status_release)
    JOIN Movie_Company AS links ON links.movie_id = source.movie_id
    WHERE source.status = ''Released'' AND source.release_date >= ''1888-01-01'' AND source.release_date <= ''2026-11-24''
    GROUP BY links.company_id
    HAVING COUNT(*) >= ?
    ORDER BY movie_count DESC, links.company_id ASC
    LIMIT ?
) AS ranked
JOIN Production_Company AS c ON c.company_id = ranked.company_id
JOIN Movie_Company AS mc ON mc.company_id = ranked.company_id
JOIN Movie AS m ON m.movie_id = mc.movie_id
WHERE m.status = ''Released'' AND m.release_date >= ''1888-01-01'' AND m.release_date <= ''2026-11-24''
GROUP BY c.company_id, c.name
ORDER BY movie_count DESC, c.company_id ASC';

EXECUTE company_comparisons USING @minimum_movie_count, @result_limit;
DEALLOCATE PREPARE company_comparisons;
