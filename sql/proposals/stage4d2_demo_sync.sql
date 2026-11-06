-- Review only. Apply after the 4D-1 proposal in an explicitly selected schema.
CREATE DEFINER='movie_demo_definer'@'localhost' SQL SECURITY DEFINER VIEW Demo_Sync_State AS
    SELECT s.movie_id, s.revision, s.synced_revision, s.is_deleted,
           IF(s.is_deleted, m.movie_id IS NULL, COALESCE(m.app_owned = TRUE, FALSE)) AS valid_owner,
           IF(m.app_owned AND NOT s.is_deleted, m.title, NULL) AS title,
           IF(m.app_owned AND NOT s.is_deleted, m.release_date, NULL) AS release_date,
           IF(m.app_owned AND NOT s.is_deleted, m.budget, NULL) AS budget,
           IF(m.app_owned AND NOT s.is_deleted, m.vote_average, NULL) AS vote_average
    FROM Demo_Movie_State AS s LEFT JOIN Movie AS m ON m.movie_id = s.movie_id;

DELIMITER //
CREATE DEFINER='movie_demo_definer'@'localhost' PROCEDURE demo_sync_ack(
    IN id_arg BIGINT UNSIGNED, IN applied_revision BIGINT UNSIGNED
)
SQL SECURITY DEFINER
BEGIN
    UPDATE Demo_Movie_State AS s LEFT JOIN Movie AS m ON m.movie_id = s.movie_id
       SET s.synced_revision = applied_revision
     WHERE s.movie_id = id_arg AND s.revision = applied_revision
       AND s.synced_revision < applied_revision
       AND IF(s.is_deleted, m.movie_id IS NULL, m.app_owned = TRUE);
    IF ROW_COUNT() = 0 AND NOT EXISTS (
        SELECT 1 FROM Demo_Sync_State WHERE movie_id = id_arg AND valid_owner
          AND revision = applied_revision AND synced_revision = applied_revision
    ) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO=31101, MESSAGE_TEXT='Refresh demo sync state';
    END IF;
END//
DELIMITER ;

-- Additional privileges only. DB_NAME is the reviewed schema name.
-- GRANT UPDATE (synced_revision) ON DB_NAME.Demo_Movie_State TO 'movie_demo_definer'@'localhost';
-- GRANT SELECT ON DB_NAME.Demo_Sync_State TO 'movie_demo_definer'@'localhost';
-- GRANT EXECUTE ON PROCEDURE DB_NAME.demo_sync_ack TO 'movie_demo_definer'@'localhost';
-- GRANT SELECT ON DB_NAME.Demo_Sync_State TO 'movie_demo_sync'@'localhost';
-- GRANT EXECUTE ON PROCEDURE DB_NAME.demo_sync_ack TO 'movie_demo_sync'@'localhost';
