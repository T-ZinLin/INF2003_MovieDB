-- Run from the repository root with mysql/mariadb, stopping on any error.
-- SOURCE is a CLI command, not server SQL. See docs/database_import.md.
-- Deliberately fail if the database already exists; no destructive reset.
CREATE DATABASE `movie_industry_db`
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `movie_industry_db`;
SOURCE sql/schema.sql;
