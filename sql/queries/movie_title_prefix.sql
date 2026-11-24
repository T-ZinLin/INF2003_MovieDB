-- Stage 2A: case-insensitive literal title-prefix search.
-- Run this entire script in one MySQL 8.4 session (UTF-8 connection).
USE `movie_industry_db`;

-- Example inputs. Future application: require a nonempty prefix and a positive,
-- bounded integer limit; bind values through the driver, never interpolate SQL.
SET @title_prefix = 'Star';
SET @result_limit = 20;

-- Escape the escape character FIRST, then SQL LIKE wildcards. Backslashes are
-- ordinary search text because '=' is the explicit LIKE escape character.
SET @title_pattern = CONCAT(
    REPLACE(REPLACE(REPLACE(@title_prefix, '=', '=='), '%', '=%'), '_', '=_'),
    '%'
);

-- The column's utf8mb4_unicode_ci collation supplies case-insensitive matching.
-- Alphabetical ordering, then unique ID, supports stable browsing with the
-- existing title index. No LOWER(title) or leading wildcard is needed.
-- Future Python: reuse this SELECT with driver placeholders and the escaped
-- pattern plus limit as bound parameters; do not send the PREPARE wrapper.
-- To inspect the plan, prefix SELECT inside this string with EXPLAIN.
PREPARE movie_title_prefix FROM '
SELECT m.movie_id, m.title, m.release_date,
       m.vote_average, m.vote_count, m.popularity, m.poster_path
FROM Movie AS m
WHERE m.title LIKE ? ESCAPE ''=''
ORDER BY m.title ASC, m.movie_id ASC
LIMIT ?';

EXECUTE movie_title_prefix USING @title_pattern, @result_limit;
DEALLOCATE PREPARE movie_title_prefix;
