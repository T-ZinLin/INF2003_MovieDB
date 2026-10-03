-- Bulk import of the nine processed CSVs via lossless escaped TSV transport.
-- FIRST: python src/database/prepare_import.py
-- Run from the repository root; LOCAL paths are relative to the client cwd.
-- Run as a batch that STOPS on errors. Never use --force or an interactive SOURCE.
-- All destination tables must be empty. All nine loads form one InnoDB transaction.
-- No FK/unique checks are disabled. A warning or wrong row count raises a
-- duplicate-key error in import_guard; the batch connection must then close,
-- rolling back uncommitted data. See docs/database_import.md for the runner.
USE `movie_industry_db`;
SET NAMES utf8mb4;
SET SESSION sql_mode = 'STRICT_ALL_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION foreign_key_checks = 1;
SET SESSION unique_checks = 1;
SET SESSION max_error_count = 64;
SET SESSION sql_notes = 1;

CREATE TEMPORARY TABLE import_guard (failure TINYINT NOT NULL PRIMARY KEY) ENGINE=InnoDB;
INSERT INTO import_guard VALUES (0);

START TRANSACTION;
-- Deliberate duplicate key if any destination table is populated.
INSERT INTO import_guard (failure)
SELECT 0 WHERE EXISTS (SELECT 1 FROM `Movie` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Genre` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Production_Company` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Country` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Language` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Movie_Genre` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Movie_Company` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Movie_Country` LIMIT 1)
    OR EXISTS (SELECT 1 FROM `Movie_Language` LIMIT 1);

-- Movie: expected 1,499,494 rows.
LOAD DATA LOCAL INFILE 'data/import/movies.tsv'
INTO TABLE `Movie`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`movie_id`, `title`, `original_title`, `release_date`, `runtime`, `overview`, `tagline`, `status`, `adult`, `budget`, `revenue`, `popularity`, `vote_average`, `vote_count`, `original_language`, `imdb_id`, `homepage`, `poster_path`, `backdrop_path`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Movie' AS loaded_table, @loaded_rows AS loaded_rows,
       1499494 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 1499494;

-- Genre: expected 19 rows.
LOAD DATA LOCAL INFILE 'data/import/genres.tsv'
INTO TABLE `Genre`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`genre_id`, `name`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Genre' AS loaded_table, @loaded_rows AS loaded_rows,
       19 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 19;

-- Production_Company: expected 196,374 rows.
LOAD DATA LOCAL INFILE 'data/import/production_companies.tsv'
INTO TABLE `Production_Company`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`company_id`, `name`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Production_Company' AS loaded_table, @loaded_rows AS loaded_rows,
       196374 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 196374;

-- Country: expected 250 rows.
LOAD DATA LOCAL INFILE 'data/import/countries.tsv'
INTO TABLE `Country`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`country_id`, `name`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Country' AS loaded_table, @loaded_rows AS loaded_rows,
       250 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 250;

-- Language: expected 186 rows.
LOAD DATA LOCAL INFILE 'data/import/languages.tsv'
INTO TABLE `Language`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`language_id`, `name`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Language' AS loaded_table, @loaded_rows AS loaded_rows,
       186 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 186;

-- Movie_Genre: expected 1,258,628 rows.
LOAD DATA LOCAL INFILE 'data/import/movie_genres.tsv'
INTO TABLE `Movie_Genre`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`movie_id`, `genre_id`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Movie_Genre' AS loaded_table, @loaded_rows AS loaded_rows,
       1258628 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 1258628;

-- Movie_Company: expected 887,215 rows.
LOAD DATA LOCAL INFILE 'data/import/movie_companies.tsv'
INTO TABLE `Movie_Company`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`movie_id`, `company_id`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Movie_Company' AS loaded_table, @loaded_rows AS loaded_rows,
       887215 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 887215;

-- Movie_Country: expected 828,652 rows.
LOAD DATA LOCAL INFILE 'data/import/movie_countries.tsv'
INTO TABLE `Movie_Country`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`movie_id`, `country_id`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Movie_Country' AS loaded_table, @loaded_rows AS loaded_rows,
       828652 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 828652;

-- Movie_Language: expected 873,795 rows.
LOAD DATA LOCAL INFILE 'data/import/movie_languages.tsv'
INTO TABLE `Movie_Language`
CHARACTER SET utf8mb4
FIELDS TERMINATED BY '\t' ENCLOSED BY '' ESCAPED BY '\\'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(`movie_id`, `language_id`);
GET DIAGNOSTICS @load_conditions = NUMBER, @loaded_rows = ROW_COUNT;
SHOW WARNINGS;
SELECT 'Movie_Language' AS loaded_table, @loaded_rows AS loaded_rows,
       873795 AS expected_rows, @load_conditions AS diagnostic_conditions;
INSERT INTO import_guard (failure)
SELECT 0 WHERE @load_conditions <> 0 OR @loaded_rows <> 873795;

COMMIT;
SELECT 'All nine loads committed with expected counts and no diagnostics' AS import_result;

