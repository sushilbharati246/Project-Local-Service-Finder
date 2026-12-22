-- US 8.1 Part 6 - notification category settings.
-- Run once in MySQL Workbench against the same project database. Back up first.
-- Change USE only if config.py points to a different database.
USE local_service_finder_merged;

-- One row per account and category, written when the account saves its settings.
-- No row means the category is on, so existing accounts keep receiving every alert.
CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id INT NOT NULL,
    category VARCHAR(40) NOT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    updated_at DATETIME NOT NULL,
    PRIMARY KEY (user_id, category),
    CONSTRAINT fk_notification_pref_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT chk_notification_pref_enabled CHECK (enabled IN (0, 1))
) ENGINE=InnoDB;

-- Safe to rerun. Read-only check: expect 4 columns and a 2-column primary key.
SHOW CREATE TABLE notification_preferences;
SELECT
    (SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='notification_preferences'
        AND COLUMN_NAME IN ('user_id','category','enabled','updated_at')) AS columns_found,
    (SELECT COUNT(*) FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='notification_preferences'
        AND INDEX_NAME='PRIMARY') AS primary_key_columns;
