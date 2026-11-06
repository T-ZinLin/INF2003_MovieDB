-- Stage 4D-4. DBA review only. Requires a newly provisioned movie_demo schema
-- and the three approved local identities. Run in batch mode, stop on error.
USE movie_demo;

CREATE TABLE movie_demo.Movie (
    movie_id BIGINT UNSIGNED PRIMARY KEY CHECK (movie_id BETWEEN 4611686018427387904 AND 9223372036854775807),
    title VARCHAR(500) NOT NULL CHECK (CHAR_LENGTH(TRIM(title)) > 0),
    release_date DATE NULL,
    budget BIGINT NULL CHECK (budget IS NULL OR budget > 0),
    vote_average DECIMAL(5,3) NULL CHECK (vote_average IS NULL OR vote_average BETWEEN 0 AND 10),
    app_owned BOOLEAN NOT NULL DEFAULT FALSE INVISIBLE CHECK (app_owned IN (0,1))
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Keep the identity after deletion so a retry can remove the Mongo projection.
CREATE TABLE movie_demo.Demo_Movie_State (
    movie_id BIGINT UNSIGNED PRIMARY KEY,
    revision BIGINT UNSIGNED NOT NULL DEFAULT 1,
    synced_revision BIGINT UNSIGNED NOT NULL DEFAULT 0,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    CHECK (movie_id BETWEEN 4611686018427387904 AND 9223372036854775807),
    CHECK (revision BETWEEN 1 AND 9223372036854775807 AND synced_revision <= revision),
    CHECK (is_deleted IN (0, 1))
) ENGINE=InnoDB;


CREATE DEFINER='movie_demo_definer'@'localhost' SQL SECURITY DEFINER VIEW movie_demo.Demo_Movie AS
    SELECT m.movie_id, m.title, m.release_date, m.budget, m.vote_average, s.revision
    FROM movie_demo.Movie AS m JOIN movie_demo.Demo_Movie_State AS s ON s.movie_id = m.movie_id
    WHERE m.app_owned = TRUE AND s.is_deleted = FALSE;

-- The caller commits. A failed CALL rolls back even when executed directly
-- outside the Python repository. No SQL from a caller is executed as definer.
DELIMITER //
CREATE DEFINER='movie_demo_definer'@'localhost' PROCEDURE movie_demo.demo_movie_write(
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
        IF EXISTS (SELECT 1 FROM movie_industry_db.Movie AS imported WHERE imported.movie_id = id_arg) THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=1062, MESSAGE_TEXT='ID belongs to the imported catalogue';
        END IF;
        INSERT INTO movie_demo.Demo_Movie_State (movie_id) VALUES (id_arg);
        INSERT INTO movie_demo.Movie (movie_id,title,release_date,budget,vote_average,app_owned)
            VALUES (id_arg,title_arg,date_arg,budget_arg,rating_arg,TRUE);
    ELSE
        SELECT s.revision INTO current_revision FROM movie_demo.Demo_Movie_State AS s
            JOIN movie_demo.Movie AS m ON m.movie_id = s.movie_id
            WHERE s.movie_id = id_arg AND s.is_deleted = FALSE AND m.app_owned = TRUE
            FOR UPDATE;
        IF current_revision IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31001, MESSAGE_TEXT='Not an active demonstration ID';
        END IF;
        IF expected IS NULL OR expected <> current_revision THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31002, MESSAGE_TEXT='Stale revision';
        END IF;
        IF action_name = 'delete' THEN
            DELETE FROM movie_demo.Movie WHERE movie_id = id_arg AND app_owned = TRUE;
        ELSE
            UPDATE movie_demo.Movie SET
                title = IF(FIND_IN_SET('title',supplied),title_arg,title),
                release_date = IF(FIND_IN_SET('release_date',supplied),date_arg,release_date),
                budget = IF(FIND_IN_SET('budget',supplied),budget_arg,budget),
                vote_average = IF(FIND_IN_SET('vote_average',supplied),rating_arg,vote_average)
                WHERE movie_id = id_arg AND app_owned = TRUE;
        END IF;
        UPDATE movie_demo.Demo_Movie_State SET revision = revision + 1, is_deleted = (action_name = 'delete')
            WHERE movie_id = id_arg;
    END IF;
END//
DELIMITER ;

CREATE DEFINER='movie_demo_definer'@'localhost' SQL SECURITY DEFINER VIEW movie_demo.Demo_Sync_State AS
    SELECT s.movie_id, s.revision, s.synced_revision, s.is_deleted,
           IF(s.is_deleted, m.movie_id IS NULL, COALESCE(m.app_owned = TRUE, FALSE)) AS valid_owner,
           IF(m.app_owned AND NOT s.is_deleted, m.title, NULL) AS title,
           IF(m.app_owned AND NOT s.is_deleted, m.release_date, NULL) AS release_date,
           IF(m.app_owned AND NOT s.is_deleted, m.budget, NULL) AS budget,
           IF(m.app_owned AND NOT s.is_deleted, m.vote_average, NULL) AS vote_average
    FROM movie_demo.Demo_Movie_State AS s LEFT JOIN movie_demo.Movie AS m ON m.movie_id = s.movie_id;

DELIMITER //
CREATE DEFINER='movie_demo_definer'@'localhost' PROCEDURE movie_demo.demo_sync_ack(
    IN id_arg BIGINT UNSIGNED, IN applied_revision BIGINT UNSIGNED
)
SQL SECURITY DEFINER
BEGIN
    UPDATE movie_demo.Demo_Movie_State AS s LEFT JOIN movie_demo.Movie AS m ON m.movie_id = s.movie_id
       SET s.synced_revision = applied_revision
     WHERE s.movie_id = id_arg AND s.revision = applied_revision
       AND s.synced_revision < applied_revision
       AND IF(s.is_deleted, m.movie_id IS NULL, m.app_owned = TRUE);
    IF ROW_COUNT() = 0 AND NOT EXISTS (
        SELECT 1 FROM movie_demo.Demo_Sync_State WHERE movie_id = id_arg AND valid_owner
          AND revision = applied_revision AND synced_revision = applied_revision
    ) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31101, MESSAGE_TEXT='Refresh demo sync state';
    END IF;
END//
DELIMITER ;

-- Effective runtime grants. Accounts are provisioned separately.
GRANT SELECT (movie_id) ON movie_industry_db.Movie TO 'movie_demo_definer'@'localhost';
GRANT SELECT (movie_id,title,release_date,budget,vote_average,app_owned),
    INSERT (movie_id,title,release_date,budget,vote_average,app_owned),
    UPDATE (title,release_date,budget,vote_average), DELETE ON movie_demo.Movie TO 'movie_demo_definer'@'localhost';
GRANT SELECT, INSERT (movie_id), UPDATE (revision,is_deleted) ON movie_demo.Demo_Movie_State TO 'movie_demo_definer'@'localhost';
GRANT EXECUTE ON PROCEDURE movie_demo.demo_movie_write TO 'movie_demo_definer'@'localhost';
GRANT SELECT ON movie_demo.Demo_Movie TO 'movie_demo_writer'@'localhost';
GRANT EXECUTE ON PROCEDURE movie_demo.demo_movie_write TO 'movie_demo_writer'@'localhost';
GRANT UPDATE (synced_revision) ON movie_demo.Demo_Movie_State TO 'movie_demo_definer'@'localhost';
GRANT SELECT ON movie_demo.Demo_Sync_State TO 'movie_demo_definer'@'localhost';
GRANT EXECUTE ON PROCEDURE movie_demo.demo_sync_ack TO 'movie_demo_definer'@'localhost';
GRANT SELECT ON movie_demo.Demo_Sync_State TO 'movie_demo_sync'@'localhost';
GRANT EXECUTE ON PROCEDURE movie_demo.demo_sync_ack TO 'movie_demo_sync'@'localhost';
