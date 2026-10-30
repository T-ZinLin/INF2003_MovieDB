-- Read-only structural checks. Select the same database used for schema.sql.
-- Expected: 9 application tables, 9 PKs, 8 FKs, 4 UNIQUE name constraints,
-- 17 CHECK constraints, 25 physical indexes (9 PK + 4 UNIQUE + 12 secondary).
-- These metadata checks do not prove runtime constraint enforcement.

SELECT DATABASE() AS selected_database, VERSION() AS server_version;
SHOW VARIABLES WHERE Variable_name IN
    ('sql_mode', 'foreign_key_checks', 'check_constraint_checks',
     'innodb_page_size', 'lower_case_table_names');
SHOW TABLES;
DESCRIBE `Movie`;
DESCRIBE `Genre`;
DESCRIBE `Production_Company`;
DESCRIBE `Country`;
DESCRIBE `Language`;
DESCRIBE `Movie_Genre`;
DESCRIBE `Movie_Company`;
DESCRIBE `Movie_Country`;
DESCRIBE `Movie_Language`;

-- SHOW CREATE captures the server's effective DDL, including CHECK clauses.
SHOW CREATE TABLE `Movie`;
SHOW CREATE TABLE `Genre`;
SHOW CREATE TABLE `Production_Company`;
SHOW CREATE TABLE `Country`;
SHOW CREATE TABLE `Language`;
SHOW CREATE TABLE `Movie_Genre`;
SHOW CREATE TABLE `Movie_Company`;
SHOW CREATE TABLE `Movie_Country`;
SHOW CREATE TABLE `Movie_Language`;

-- Scope below is the current application database (use a dedicated schema).
SELECT TABLE_NAME, ENGINE, TABLE_COLLATION, ROW_FORMAT
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_NAME;

SELECT TABLE_NAME, ORDINAL_POSITION, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE,
       COLUMN_DEFAULT, CHARACTER_MAXIMUM_LENGTH, NUMERIC_PRECISION,
       NUMERIC_SCALE, CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_NAME, ORDINAL_POSITION;

-- PK columns and their order. Junction PKs must start with movie_id.
SELECT TABLE_NAME, COLUMN_NAME, ORDINAL_POSITION
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = DATABASE() AND CONSTRAINT_NAME = 'PRIMARY'
ORDER BY TABLE_NAME, ORDINAL_POSITION;

-- All constraints and counts (expect PK=9, FK=8, UNIQUE=4, CHECK=17).
SELECT TABLE_NAME, CONSTRAINT_NAME, CONSTRAINT_TYPE
FROM information_schema.TABLE_CONSTRAINTS
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_NAME, CONSTRAINT_TYPE, CONSTRAINT_NAME;

SELECT CONSTRAINT_TYPE, COUNT(*) AS constraint_count
FROM information_schema.TABLE_CONSTRAINTS
WHERE TABLE_SCHEMA = DATABASE()
GROUP BY CONSTRAINT_TYPE
ORDER BY CONSTRAINT_TYPE;

-- FK endpoints and explicitly chosen parent update/delete restrictions.
SELECT k.TABLE_NAME, k.CONSTRAINT_NAME, k.COLUMN_NAME,
       k.REFERENCED_TABLE_NAME, k.REFERENCED_COLUMN_NAME,
       r.DELETE_RULE, r.UPDATE_RULE
FROM information_schema.KEY_COLUMN_USAGE AS k
JOIN information_schema.REFERENTIAL_CONSTRAINTS AS r
  ON r.CONSTRAINT_SCHEMA = k.CONSTRAINT_SCHEMA
 AND r.CONSTRAINT_NAME = k.CONSTRAINT_NAME
 AND r.TABLE_NAME = k.TABLE_NAME
WHERE k.TABLE_SCHEMA = DATABASE() AND k.REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY k.TABLE_NAME, k.CONSTRAINT_NAME, k.ORDINAL_POSITION;

-- Index key parts, direction (COLLATION A/D), uniqueness and prefix truncation.
SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME,
       COLLATION, SUB_PART, INDEX_TYPE
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

-- CHECK_CONSTRAINTS columns below are shared by the stated server families.
SELECT t.TABLE_NAME, t.CONSTRAINT_NAME, c.CHECK_CLAUSE
FROM information_schema.TABLE_CONSTRAINTS AS t
JOIN information_schema.CHECK_CONSTRAINTS AS c
  ON c.CONSTRAINT_SCHEMA = t.CONSTRAINT_SCHEMA
 AND c.CONSTRAINT_NAME = t.CONSTRAINT_NAME
WHERE t.TABLE_SCHEMA = DATABASE() AND t.CONSTRAINT_TYPE = 'CHECK'
ORDER BY t.TABLE_NAME, t.CONSTRAINT_NAME;

-- No data inserts: confirm binary comparison distinguishes the example names.
-- Expected result: 0. This checks the collation, not the table's unique index.
SELECT _utf8mb4'Example Studios' COLLATE utf8mb4_bin =
       _utf8mb4'example studios' COLLATE utf8mb4_bin AS differently_cased_names_equal;
