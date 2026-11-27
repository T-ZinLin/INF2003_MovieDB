-- Broader industry analytics: source status Released; dates 1888-01-01 through 2026-11-24.
-- No base vote minimum or adult exclusion. Rating metrics require 1,000+ votes.
-- See docs/analytics_policy.md. Original tables and views remain unchanged.
USE `movie_industry_db`;
SET @result_limit = 5;

PREPARE spoken_language_analysis FROM '
SELECT /*+ MAX_EXECUTION_TIME(10000) SET_VAR(join_buffer_size=16777216) */
       d.language_id, d.name AS spoken_language_name, ranked.movie_count,
       ranked.movie_count AS dated_movie_count, 0 AS undated_movie_count,
       ranked.popularity_known_movie_count, ranked.avg_popularity
FROM (
    SELECT /*+ BNL(p) JOIN_ORDER(m,p,j) */ j.language_id, COUNT(*) AS movie_count,
           COUNT(p.popularity) AS popularity_known_movie_count,
           AVG(p.popularity) AS avg_popularity
    FROM Movie AS m USE INDEX (idx_movie_status_release)
    JOIN Movie AS p USE INDEX (idx_movie_popularity) ON p.movie_id = m.movie_id
    JOIN Movie_Language AS j ON j.movie_id = m.movie_id
    WHERE m.status = ''Released'' AND m.release_date >= ''1888-01-01'' AND m.release_date <= ''2026-11-24''
    GROUP BY j.language_id
    ORDER BY movie_count DESC, j.language_id ASC
    LIMIT ?
) AS ranked
JOIN Language AS d ON d.language_id = ranked.language_id
ORDER BY ranked.movie_count DESC, d.language_id ASC';

EXECUTE spoken_language_analysis USING @result_limit;
DEALLOCATE PREPARE spoken_language_analysis;
