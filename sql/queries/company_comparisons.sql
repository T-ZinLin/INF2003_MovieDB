-- Stage 2B company-comparison example, optimized during Stage 2C.
-- Rank labels using the covering junction index, then fetch movie details only
-- for the selected labels. The reusable v_company_analytics view stays unchanged.
-- Labels are source-derived, not verified entities; ambiguous ETL links remain
-- excluded. The fixed rating threshold and NULL handling match the view.
USE `movie_industry_db`;
SET @minimum_movie_count = 1;
SET @result_limit = 5;

-- COUNT(mc.movie_id) equals the view's COUNT(m.movie_id) because the existing
-- foreign key requires each association to reference a Movie. LEFT JOIN keeps
-- unlinked labels eligible when the configured minimum is zero.
PREPARE company_comparisons FROM '
SELECT c.company_id, c.name AS company_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       MIN(m.release_date) AS first_release_date,
       MAX(m.release_date) AS latest_release_date,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS rated_movie_count_min100,
       AVG(CASE WHEN m.vote_count >= 100 THEN m.vote_average END)
           AS avg_rating_min100
FROM (
    SELECT c0.company_id, COUNT(mc0.movie_id) AS movie_count
    FROM Production_Company AS c0
    LEFT JOIN Movie_Company AS mc0 ON mc0.company_id = c0.company_id
    GROUP BY c0.company_id
    HAVING COUNT(mc0.movie_id) >= ?
    ORDER BY movie_count DESC, c0.company_id ASC
    LIMIT ?
) AS selected
JOIN Production_Company AS c ON c.company_id = selected.company_id
LEFT JOIN Movie_Company AS mc ON mc.company_id = c.company_id
LEFT JOIN Movie AS m ON m.movie_id = mc.movie_id
GROUP BY c.company_id, c.name
ORDER BY movie_count DESC, c.company_id ASC';

EXECUTE company_comparisons USING @minimum_movie_count, @result_limit;
DEALLOCATE PREPARE company_comparisons;
