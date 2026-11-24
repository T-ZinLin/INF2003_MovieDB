-- Current application query: company_comparisons.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @minimum_movie_count = 1;
SET @result_limit = 5;

PREPARE company_comparisons FROM '
WITH catalogue_candidates AS (
    SELECT DISTINCT movie_id
    FROM Movie FORCE INDEX (idx_movie_rating_votes_id)
    WHERE vote_count >= 1000
)

SELECT /*+ MAX_EXECUTION_TIME(10000) JOIN_ORDER(eligible, m, mc, c) */ c.company_id, c.name AS company_name,
       COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       MIN(m.release_date) AS first_release_date,
       MAX(m.release_date) AS latest_release_date,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity,
       COUNT(m.vote_average) AS rated_movie_count,
       AVG(m.vote_average) AS avg_rating
FROM catalogue_candidates AS eligible
JOIN Movie AS m ON m.movie_id = eligible.movie_id
JOIN Movie_Company AS mc ON mc.movie_id = m.movie_id
JOIN Production_Company AS c ON c.company_id = mc.company_id
WHERE m.vote_count >= 1000 AND m.release_date <= ''2026-11-24''
GROUP BY c.company_id, c.name
HAVING COUNT(m.movie_id) >= ?
ORDER BY movie_count DESC, c.company_id ASC
LIMIT ?';

EXECUTE company_comparisons USING @minimum_movie_count, @result_limit;
DEALLOCATE PREPARE company_comparisons;
