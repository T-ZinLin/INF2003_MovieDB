-- Read-only checks after import. All counts refer to docs/datatype_review.json.
-- Run separately after a successful import. No analytics or schema changes.
USE `movie_industry_db`;

-- Expect matches_expected = 1 for every table.
SELECT 'Movie' AS table_name, COUNT(*) AS actual_rows, 1499494 AS expected_rows,
       COUNT(*) = 1499494 AS matches_expected FROM `Movie`
UNION ALL
SELECT 'Genre' AS table_name, COUNT(*) AS actual_rows, 19 AS expected_rows,
       COUNT(*) = 19 AS matches_expected FROM `Genre`
UNION ALL
SELECT 'Production_Company' AS table_name, COUNT(*) AS actual_rows, 196374 AS expected_rows,
       COUNT(*) = 196374 AS matches_expected FROM `Production_Company`
UNION ALL
SELECT 'Country' AS table_name, COUNT(*) AS actual_rows, 250 AS expected_rows,
       COUNT(*) = 250 AS matches_expected FROM `Country`
UNION ALL
SELECT 'Language' AS table_name, COUNT(*) AS actual_rows, 186 AS expected_rows,
       COUNT(*) = 186 AS matches_expected FROM `Language`
UNION ALL
SELECT 'Movie_Genre' AS table_name, COUNT(*) AS actual_rows, 1258628 AS expected_rows,
       COUNT(*) = 1258628 AS matches_expected FROM `Movie_Genre`
UNION ALL
SELECT 'Movie_Company' AS table_name, COUNT(*) AS actual_rows, 887215 AS expected_rows,
       COUNT(*) = 887215 AS matches_expected FROM `Movie_Company`
UNION ALL
SELECT 'Movie_Country' AS table_name, COUNT(*) AS actual_rows, 828652 AS expected_rows,
       COUNT(*) = 828652 AS matches_expected FROM `Movie_Country`
UNION ALL
SELECT 'Movie_Language' AS table_name, COUNT(*) AS actual_rows, 873795 AS expected_rows,
       COUNT(*) = 873795 AS matches_expected FROM `Movie_Language`;

-- Primary-key uniqueness: duplicate_rows must be zero for all nine tables.
SELECT 'Movie' AS table_name,
       COUNT(*) - COUNT(DISTINCT `movie_id`) AS duplicate_rows FROM `Movie`
UNION ALL
SELECT 'Genre' AS table_name,
       COUNT(*) - COUNT(DISTINCT `genre_id`) AS duplicate_rows FROM `Genre`
UNION ALL
SELECT 'Production_Company' AS table_name,
       COUNT(*) - COUNT(DISTINCT `company_id`) AS duplicate_rows FROM `Production_Company`
UNION ALL
SELECT 'Country' AS table_name,
       COUNT(*) - COUNT(DISTINCT `country_id`) AS duplicate_rows FROM `Country`
UNION ALL
SELECT 'Language' AS table_name,
       COUNT(*) - COUNT(DISTINCT `language_id`) AS duplicate_rows FROM `Language`
UNION ALL
SELECT 'Movie_Genre' AS table_name,
       COUNT(*) - COUNT(DISTINCT `movie_id`, `genre_id`) AS duplicate_rows FROM `Movie_Genre`
UNION ALL
SELECT 'Movie_Company' AS table_name,
       COUNT(*) - COUNT(DISTINCT `movie_id`, `company_id`) AS duplicate_rows FROM `Movie_Company`
UNION ALL
SELECT 'Movie_Country' AS table_name,
       COUNT(*) - COUNT(DISTINCT `movie_id`, `country_id`) AS duplicate_rows FROM `Movie_Country`
UNION ALL
SELECT 'Movie_Language' AS table_name,
       COUNT(*) - COUNT(DISTINCT `movie_id`, `language_id`) AS duplicate_rows FROM `Movie_Language`;

-- Duplicate junction pairs: expect zero groups for each junction.
SELECT 'Movie_Genre' AS junction_table, COUNT(*) AS duplicate_pairs FROM (
    SELECT `movie_id`, `genre_id` FROM `Movie_Genre`
    GROUP BY `movie_id`, `genre_id` HAVING COUNT(*) > 1
) AS duplicates
UNION ALL
SELECT 'Movie_Company' AS junction_table, COUNT(*) AS duplicate_pairs FROM (
    SELECT `movie_id`, `company_id` FROM `Movie_Company`
    GROUP BY `movie_id`, `company_id` HAVING COUNT(*) > 1
) AS duplicates
UNION ALL
SELECT 'Movie_Country' AS junction_table, COUNT(*) AS duplicate_pairs FROM (
    SELECT `movie_id`, `country_id` FROM `Movie_Country`
    GROUP BY `movie_id`, `country_id` HAVING COUNT(*) > 1
) AS duplicates
UNION ALL
SELECT 'Movie_Language' AS junction_table, COUNT(*) AS duplicate_pairs FROM (
    SELECT `movie_id`, `language_id` FROM `Movie_Language`
    GROUP BY `movie_id`, `language_id` HAVING COUNT(*) > 1
) AS duplicates;

-- Orphan foreign keys: each of the eight results must be zero.
SELECT 'Movie_Genre.movie_id -> Movie' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Genre` AS j LEFT JOIN `Movie` AS p ON p.`movie_id` = j.`movie_id`
WHERE p.`movie_id` IS NULL
UNION ALL
SELECT 'Movie_Genre.genre_id -> Genre' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Genre` AS j LEFT JOIN `Genre` AS p ON p.`genre_id` = j.`genre_id`
WHERE p.`genre_id` IS NULL
UNION ALL
SELECT 'Movie_Company.movie_id -> Movie' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Company` AS j LEFT JOIN `Movie` AS p ON p.`movie_id` = j.`movie_id`
WHERE p.`movie_id` IS NULL
UNION ALL
SELECT 'Movie_Company.company_id -> Production_Company' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Company` AS j LEFT JOIN `Production_Company` AS p ON p.`company_id` = j.`company_id`
WHERE p.`company_id` IS NULL
UNION ALL
SELECT 'Movie_Country.movie_id -> Movie' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Country` AS j LEFT JOIN `Movie` AS p ON p.`movie_id` = j.`movie_id`
WHERE p.`movie_id` IS NULL
UNION ALL
SELECT 'Movie_Country.country_id -> Country' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Country` AS j LEFT JOIN `Country` AS p ON p.`country_id` = j.`country_id`
WHERE p.`country_id` IS NULL
UNION ALL
SELECT 'Movie_Language.movie_id -> Movie' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Language` AS j LEFT JOIN `Movie` AS p ON p.`movie_id` = j.`movie_id`
WHERE p.`movie_id` IS NULL
UNION ALL
SELECT 'Movie_Language.language_id -> Language' AS reference_check, COUNT(*) AS orphan_rows
FROM `Movie_Language` AS j LEFT JOIN `Language` AS p ON p.`language_id` = j.`language_id`
WHERE p.`language_id` IS NULL;

-- NULLs distinguish unknown financial/runtime data from zero.
SELECT COUNT(*) - COUNT(budget) AS null_budgets, 1411281 AS expected_null_budgets,
       COUNT(*) - COUNT(revenue) AS null_revenues, 1474046 AS expected_null_revenues,
       COUNT(*) - COUNT(runtime) AS null_runtimes, 474737 AS expected_null_runtimes
FROM `Movie`;

SELECT MIN(vote_average) AS min_vote_average, MAX(vote_average) AS max_vote_average,
       0 AS expected_min_vote_average, 10 AS expected_max_vote_average,
       MIN(revenue) AS min_revenue, MAX(revenue) AS max_revenue,
       1 AS expected_min_revenue, 4999999999 AS expected_max_revenue,
       MIN(popularity) AS min_popularity, MAX(popularity) AS max_popularity,
       0 AS expected_min_popularity, 2994.357 AS expected_max_popularity
FROM `Movie`;

-- Known precision regression: equality must be 1, with all 16 fractional digits.
SELECT movie_id, popularity, popularity = 0.1928571428571428 AS exact_popularity
FROM `Movie` WHERE movie_id = 1453660;

-- Small joined samples for checking identity and associations.
SELECT m.movie_id, m.title, g.genre_id, g.name AS genre
FROM `Movie_Genre` AS j
JOIN `Movie` AS m ON m.movie_id = j.movie_id
JOIN `Genre` AS g ON g.genre_id = j.genre_id
ORDER BY j.movie_id, j.genre_id LIMIT 20;

SELECT m.movie_id, m.title, c.company_id, c.name AS production_company
FROM `Movie_Company` AS j
JOIN `Movie` AS m ON m.movie_id = j.movie_id
JOIN `Production_Company` AS c ON c.company_id = j.company_id
ORDER BY j.movie_id, j.company_id LIMIT 20;

