-- Current application query: spoken_language_analysis.
-- Eligible catalogue: >= 1,000 votes, known release date <= 2026-11-24.
-- Top Rated additionally requires >= 10,000 votes in the application.
-- Filters precede aggregation and LIMIT. Original source tables/views are unchanged.
-- See docs/catalogue_policy.md; prior Stage 2 plans describe the earlier workload.
USE `movie_industry_db`;
SET @result_limit = 5;

PREPARE spoken_language_analysis FROM '
WITH catalogue_candidates AS (
    SELECT DISTINCT movie_id
    FROM Movie FORCE INDEX (idx_movie_rating_votes_id)
    WHERE vote_count >= 1000
)

SELECT /*+ MAX_EXECUTION_TIME(10000) JOIN_ORDER(eligible, m, j, d) */
       d.language_id, d.name AS spoken_language_name, COUNT(m.movie_id) AS movie_count,
       COUNT(m.release_date) AS dated_movie_count,
       COUNT(m.movie_id) - COUNT(m.release_date) AS undated_movie_count,
       COUNT(m.popularity) AS popularity_known_movie_count,
       AVG(m.popularity) AS avg_popularity
FROM catalogue_candidates AS eligible
JOIN Movie AS m ON m.movie_id = eligible.movie_id
JOIN Movie_Language AS j ON j.movie_id = m.movie_id
JOIN Language AS d ON d.language_id = j.language_id
WHERE m.vote_count >= 1000 AND m.release_date <= ''2026-11-24''
GROUP BY d.language_id, d.name
ORDER BY movie_count DESC, d.language_id ASC
LIMIT ?';

EXECUTE spoken_language_analysis USING @result_limit;
DEALLOCATE PREPARE spoken_language_analysis;
