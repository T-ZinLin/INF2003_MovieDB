-- Historical Option A, disposable 4D-1/2/3 tests only. For deployment use stage4d4_separate_demo.sql.
-- Review only. Select the approved schema explicitly. No startup migration.
-- Provision a locked, database-scoped movie_demo_definer account before installation.

-- Require instant DDL or fail. Imported rows receive the constant default.
ALTER TABLE Movie ADD COLUMN app_owned BOOLEAN NOT NULL DEFAULT FALSE INVISIBLE,
    ALGORITHM=INSTANT;

-- Keep the identity after deletion so a retry can remove the Mongo projection.
CREATE TABLE Demo_Movie_State (
    movie_id BIGINT UNSIGNED PRIMARY KEY,
    revision BIGINT UNSIGNED NOT NULL DEFAULT 1,
    synced_revision BIGINT UNSIGNED NOT NULL DEFAULT 0,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    CHECK (movie_id BETWEEN 4611686018427387904 AND 9223372036854775807),
    CHECK (revision BETWEEN 1 AND 9223372036854775807 AND synced_revision <= revision),
    CHECK (is_deleted IN (0, 1))
) ENGINE=InnoDB;


CREATE DEFINER='movie_demo_definer'@'localhost' SQL SECURITY DEFINER VIEW Demo_Movie AS
    SELECT m.movie_id, m.title, m.release_date, m.budget, m.vote_average, s.revision
    FROM Movie AS m JOIN Demo_Movie_State AS s ON s.movie_id = m.movie_id
    WHERE m.app_owned = TRUE AND s.is_deleted = FALSE;

-- The caller commits. A failed CALL rolls back even when executed directly
-- outside the Python repository. No SQL from a caller is executed as definer.
DELIMITER //
CREATE DEFINER='movie_demo_definer'@'localhost' PROCEDURE demo_movie_write(
    IN action_name VARCHAR(8), IN id_arg BIGINT UNSIGNED, IN expected BIGINT UNSIGNED,
    IN supplied SET('title','release_date','budget','vote_average'),
    IN title_arg VARCHAR(500), IN date_arg DATE, IN budget_arg BIGINT,
    IN rating_arg DECIMAL(5,3)
)
SQL SECURITY DEFINER
BEGIN
    DECLARE current_revision BIGINT UNSIGNED DEFAULT NULL;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF @@autocommit OR NOT @@foreign_key_checks OR NOT @@unique_checks THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31003, MESSAGE_TEXT='Unsafe transaction settings';
    END IF;
    IF id_arg IS NULL OR id_arg NOT BETWEEN 4611686018427387904 AND 9223372036854775807 THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31001, MESSAGE_TEXT='Not an active demonstration ID';
    END IF;
    IF action_name IS NULL OR action_name NOT IN ('create','update','delete') OR supplied IS NULL
       OR (action_name = 'create' AND (expected IS NOT NULL OR NOT FIND_IN_SET('title', supplied)))
       OR (action_name = 'update' AND supplied = '')
       OR (action_name = 'delete' AND supplied <> '')
       OR (FIND_IN_SET('title', supplied) AND (title_arg IS NULL OR CHAR_LENGTH(TRIM(title_arg)) = 0))
       OR (budget_arg IS NOT NULL AND budget_arg < 1)
       OR (rating_arg IS NOT NULL AND rating_arg NOT BETWEEN 0 AND 10) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31003, MESSAGE_TEXT='Invalid demo write';
    END IF;
    IF action_name = 'create' THEN
        INSERT INTO Demo_Movie_State (movie_id) VALUES (id_arg);
        INSERT INTO Movie (movie_id,title,release_date,budget,vote_average,app_owned)
            VALUES (id_arg,title_arg,date_arg,budget_arg,rating_arg,TRUE);
    ELSE
        SELECT s.revision INTO current_revision FROM Demo_Movie_State AS s
            JOIN Movie AS m ON m.movie_id = s.movie_id
            WHERE s.movie_id = id_arg AND s.is_deleted = FALSE AND m.app_owned = TRUE
            FOR UPDATE;
        IF current_revision IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31001, MESSAGE_TEXT='Not an active demonstration ID';
        END IF;
        IF expected IS NULL OR expected <> current_revision THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31002, MESSAGE_TEXT='Stale revision';
        END IF;
        IF action_name = 'delete' THEN
            DELETE FROM Movie WHERE movie_id = id_arg AND app_owned = TRUE;
        ELSE
            UPDATE Movie SET
                title = IF(FIND_IN_SET('title',supplied),title_arg,title),
                release_date = IF(FIND_IN_SET('release_date',supplied),date_arg,release_date),
                budget = IF(FIND_IN_SET('budget',supplied),budget_arg,budget),
                vote_average = IF(FIND_IN_SET('vote_average',supplied),rating_arg,vote_average)
                WHERE movie_id = id_arg AND app_owned = TRUE;
        END IF;
        UPDATE Demo_Movie_State SET revision = revision + 1, is_deleted = (action_name = 'delete')
            WHERE movie_id = id_arg;
    END IF;
END//
DELIMITER ;

-- Reviewable grant templates. Substitute the explicitly approved schema for
-- DB_NAME. The definer is ACCOUNT LOCK and has no global permissions. Install
-- objects as a DBA with strict SQL mode. Give the writer ONLY the last two grants.
-- GRANT SELECT (movie_id,title,release_date,budget,vote_average,app_owned),
--     INSERT (movie_id,title,release_date,budget,vote_average,app_owned),
--     UPDATE (title,release_date,budget,vote_average), DELETE ON DB_NAME.Movie TO 'movie_demo_definer'@'localhost';
-- GRANT SELECT, INSERT (movie_id), UPDATE (revision,is_deleted) ON DB_NAME.Demo_Movie_State TO 'movie_demo_definer'@'localhost';
-- GRANT EXECUTE ON PROCEDURE DB_NAME.demo_movie_write TO 'movie_demo_definer'@'localhost';
-- GRANT SELECT ON DB_NAME.Demo_Movie TO 'movie_demo_writer'@'localhost';
-- GRANT EXECUTE ON PROCEDURE DB_NAME.demo_movie_write TO 'movie_demo_writer'@'localhost';
