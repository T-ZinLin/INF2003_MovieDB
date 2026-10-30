-- INF2003 Movie Industry Intelligence Platform: relational schema only.
-- Select an EMPTY application database before executing this file.
-- Requires enforced CHECK constraints (MySQL >= 8.0.16 / MariaDB >= 10.2.1).
-- Verified target: MySQL 8.4.13, including mixed ASC/DESC index key parts.
-- InnoDB DYNAMIC with standard 16 KiB pages supports the full utf8mb4 indexes.
-- IDs come from TMDB/the ETL registry: intentionally no AUTO_INCREMENT.
-- No CREATE DATABASE, data loading, destructive reset, or IF NOT EXISTS masking.

CREATE TABLE `Movie` (
    `movie_id` BIGINT UNSIGNED NOT NULL,
    `title` VARCHAR(500) NOT NULL,
    `original_title` VARCHAR(500) NULL,
    `release_date` DATE NULL,
    `runtime` INT UNSIGNED NULL,
    `overview` TEXT NULL,
    `tagline` VARCHAR(500) NULL,
    `status` VARCHAR(30) NULL,
    `adult` BOOLEAN NULL,
    `budget` BIGINT UNSIGNED NULL,
    `revenue` BIGINT UNSIGNED NULL,
    `popularity` DECIMAL(20,16) NULL,
    `vote_average` DECIMAL(5,3) NULL,
    `vote_count` INT UNSIGNED NULL,
    `original_language` VARCHAR(10) NULL,
    `imdb_id` VARCHAR(20) NULL,
    `homepage` VARCHAR(2048) NULL,
    `poster_path` VARCHAR(255) NULL,
    `backdrop_path` VARCHAR(255) NULL,
    PRIMARY KEY (`movie_id`),
    CONSTRAINT `chk_movie_id_positive` CHECK (`movie_id` > 0),
    CONSTRAINT `chk_movie_title_nonempty` CHECK (CHAR_LENGTH(TRIM(`title`)) > 0),
    CONSTRAINT `chk_movie_runtime_nonnegative` CHECK (`runtime` IS NULL OR `runtime` >= 0),
    CONSTRAINT `chk_movie_budget_nonnegative` CHECK (`budget` IS NULL OR `budget` >= 0),
    CONSTRAINT `chk_movie_revenue_nonnegative` CHECK (`revenue` IS NULL OR `revenue` >= 0),
    CONSTRAINT `chk_movie_popularity_nonnegative` CHECK (`popularity` IS NULL OR `popularity` >= 0),
    CONSTRAINT `chk_movie_vote_average_range` CHECK (`vote_average` IS NULL OR `vote_average` BETWEEN 0 AND 10),
    CONSTRAINT `chk_movie_vote_count_nonnegative` CHECK (`vote_count` IS NULL OR `vote_count` >= 0),
    CONSTRAINT `chk_movie_adult_boolean` CHECK (`adult` IS NULL OR `adult` IN (0, 1)),
    -- Exact/prefix title search; this B-tree does not accelerate '%substring%'.
    KEY `idx_movie_title` (`title`),
    KEY `idx_movie_release_date` (`release_date`),
    KEY `idx_movie_vote_average` (`vote_average`),
    -- Retained after Stage 2C: matches rating/vote/ID ranking without filesort.
    KEY `idx_movie_rating_votes_id` (`vote_average` DESC, `vote_count` DESC, `movie_id` ASC),
    KEY `idx_movie_popularity` (`popularity`),
    KEY `idx_movie_revenue` (`revenue`),
    -- Equality on language/status followed by a release-date range.
    KEY `idx_movie_language_release` (`original_language`, `release_date`),
    KEY `idx_movie_status_release` (`status`, `release_date`)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC;

-- Binary lookup-name comparisons preserve differently cased source labels.
CREATE TABLE `Genre` (
    `genre_id` INT UNSIGNED NOT NULL,
    `name` VARCHAR(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    PRIMARY KEY (`genre_id`),
    UNIQUE KEY `uq_genre_name` (`name`),
    CONSTRAINT `chk_genre_id_positive` CHECK (`genre_id` > 0),
    CONSTRAINT `chk_genre_name_nonempty` CHECK (CHAR_LENGTH(TRIM(`name`)) > 0)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;

CREATE TABLE `Production_Company` (
    `company_id` INT UNSIGNED NOT NULL,
    `name` VARCHAR(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    PRIMARY KEY (`company_id`),
    UNIQUE KEY `uq_production_company_name` (`name`),
    CONSTRAINT `chk_company_id_positive` CHECK (`company_id` > 0),
    CONSTRAINT `chk_company_name_nonempty` CHECK (CHAR_LENGTH(TRIM(`name`)) > 0)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;

CREATE TABLE `Country` (
    `country_id` INT UNSIGNED NOT NULL,
    `name` VARCHAR(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    PRIMARY KEY (`country_id`),
    UNIQUE KEY `uq_country_name` (`name`),
    CONSTRAINT `chk_country_id_positive` CHECK (`country_id` > 0),
    CONSTRAINT `chk_country_name_nonempty` CHECK (CHAR_LENGTH(TRIM(`name`)) > 0)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;

CREATE TABLE `Language` (
    `language_id` INT UNSIGNED NOT NULL,
    `name` VARCHAR(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    PRIMARY KEY (`language_id`),
    UNIQUE KEY `uq_language_name` (`name`),
    CONSTRAINT `chk_language_id_positive` CHECK (`language_id` > 0),
    CONSTRAINT `chk_language_name_nonempty` CHECK (CHAR_LENGTH(TRIM(`name`)) > 0)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;

-- RESTRICT is intentional: delete links explicitly before deleting a referenced
-- entity. Deleting a junction row never deletes the movie or lookup entity.
-- Parent IDs are stable; re-keying linked entities requires a reviewed migration.
-- Each PK already indexes movie_id first. The reverse key supports lookup-to-
-- movie traversal and the lookup FK; no redundant movie_id-only key is added.
CREATE TABLE `Movie_Genre` (
    `movie_id` BIGINT UNSIGNED NOT NULL,
    `genre_id` INT UNSIGNED NOT NULL,
    PRIMARY KEY (`movie_id`, `genre_id`),
    KEY `idx_movie_genre_genre_movie` (`genre_id`, `movie_id`),
    CONSTRAINT `fk_movie_genre_movie` FOREIGN KEY (`movie_id`) REFERENCES `Movie` (`movie_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT `fk_movie_genre_genre` FOREIGN KEY (`genre_id`) REFERENCES `Genre` (`genre_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;

CREATE TABLE `Movie_Company` (
    `movie_id` BIGINT UNSIGNED NOT NULL,
    `company_id` INT UNSIGNED NOT NULL,
    PRIMARY KEY (`movie_id`, `company_id`),
    KEY `idx_movie_company_company_movie` (`company_id`, `movie_id`),
    CONSTRAINT `fk_movie_company_movie` FOREIGN KEY (`movie_id`) REFERENCES `Movie` (`movie_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT `fk_movie_company_company` FOREIGN KEY (`company_id`) REFERENCES `Production_Company` (`company_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;

CREATE TABLE `Movie_Country` (
    `movie_id` BIGINT UNSIGNED NOT NULL,
    `country_id` INT UNSIGNED NOT NULL,
    PRIMARY KEY (`movie_id`, `country_id`),
    KEY `idx_movie_country_country_movie` (`country_id`, `movie_id`),
    CONSTRAINT `fk_movie_country_movie` FOREIGN KEY (`movie_id`) REFERENCES `Movie` (`movie_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT `fk_movie_country_country` FOREIGN KEY (`country_id`) REFERENCES `Country` (`country_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;

CREATE TABLE `Movie_Language` (
    `movie_id` BIGINT UNSIGNED NOT NULL,
    `language_id` INT UNSIGNED NOT NULL,
    PRIMARY KEY (`movie_id`, `language_id`),
    KEY `idx_movie_language_language_movie` (`language_id`, `movie_id`),
    CONSTRAINT `fk_movie_language_movie` FOREIGN KEY (`movie_id`) REFERENCES `Movie` (`movie_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT `fk_movie_language_language` FOREIGN KEY (`language_id`) REFERENCES `Language` (`language_id`)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin ROW_FORMAT=DYNAMIC;
