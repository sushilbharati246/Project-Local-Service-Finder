-- US 5.3 Part 3: Run in MySQL Workbench BEFORE starting the updated Flask app.
-- Back up the database first. This migration preserves existing booking rows.
-- Use the database configured in config.py (default below).
USE local_service_finder_merged;

-- The original Week 3 schema and the completed Part 3 schema are recognized.
-- If there are unexpected team schema changes, stop rather than replacing them.
SET @lsf_status_type = (
    SELECT COLUMN_TYPE FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings' AND COLUMN_NAME = 'status'
);
SET @lsf_cancel_columns = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
      AND COLUMN_NAME IN ('cancellation_reason', 'cancelled_at')
);
SET @lsf_old_check = (
    SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
      AND CONSTRAINT_NAME = 'chk_booking_decline' AND CONSTRAINT_TYPE = 'CHECK'
);
SET @lsf_new_checks = (
    SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
      AND CONSTRAINT_NAME IN ('chk_booking_decline_required', 'chk_booking_cancel_required')
      AND CONSTRAINT_TYPE = 'CHECK'
);
SET @lsf_old_schema = (
    @lsf_status_type = 'enum(''pending'',''confirmed'',''declined'')'
    AND @lsf_cancel_columns = 0 AND @lsf_old_check = 1 AND @lsf_new_checks = 0
);
SET @lsf_new_schema = (
    @lsf_status_type = 'enum(''pending'',''confirmed'',''declined'',''cancelled'')'
    AND @lsf_cancel_columns = 2 AND @lsf_new_checks = 2
);

-- Both tables must be transactional for an atomic cancellation/notification.
-- Convert notifications only if an older installation did not use InnoDB.
SET @lsf_notification_ddl = IF(
    (@lsf_old_schema OR @lsf_new_schema) AND EXISTS (
        SELECT 1 FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'notifications' AND ENGINE <> 'InnoDB'
    ), 'ALTER TABLE notifications ENGINE=InnoDB',
    'SELECT ''Notification engine check complete'' AS migration_status'
);
PREPARE lsf_notification_stmt FROM @lsf_notification_ddl;
EXECUTE lsf_notification_stmt;
DEALLOCATE PREPARE lsf_notification_stmt;

-- Existing check refers to status, so replace it with the same rule in the
-- same ALTER that extends the ENUM. Append the new member, keep old values.
SET @lsf_booking_ddl = CASE
    WHEN @lsf_old_schema THEN
        'ALTER TABLE bookings
         DROP CHECK chk_booking_decline,
         MODIFY COLUMN status ENUM(''pending'',''confirmed'',''declined'',''cancelled'') NOT NULL DEFAULT ''pending'',
         ADD COLUMN cancellation_reason VARCHAR(500) NULL,
         ADD COLUMN cancelled_at DATETIME NULL,
         ADD CONSTRAINT chk_booking_decline_required CHECK (status <> ''declined'' OR
             (decline_reason IS NOT NULL AND CHAR_LENGTH(TRIM(decline_reason)) > 0)),
         ADD CONSTRAINT chk_booking_cancel_required CHECK (status <> ''cancelled'' OR
             (cancellation_reason IS NOT NULL AND CHAR_LENGTH(TRIM(cancellation_reason)) > 0 AND cancelled_at IS NOT NULL))'
    WHEN @lsf_new_schema THEN 'SELECT ''Part 3 already applied'' AS migration_status'
    ELSE 'SELECT ''STOP: Unexpected booking schema; compare SHOW CREATE TABLE bookings before continuing'' AS migration_status'
END;
PREPARE lsf_booking_stmt FROM @lsf_booking_ddl;
EXECUTE lsf_booking_stmt;
DEALLOCATE PREPARE lsf_booking_stmt;

-- Verify these results before starting Flask. Do not run Flask on STOP.
SELECT CASE
    WHEN (SELECT COLUMN_TYPE FROM information_schema.COLUMNS
          WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings' AND COLUMN_NAME = 'status')
          = 'enum(''pending'',''confirmed'',''declined'',''cancelled'')'
      AND (SELECT COUNT(*) FROM information_schema.COLUMNS
           WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
             AND COLUMN_NAME IN ('cancellation_reason','cancelled_at')) = 2
      AND (SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
           WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'bookings'
             AND CONSTRAINT_NAME IN ('chk_booking_decline_required','chk_booking_cancel_required')
             AND CONSTRAINT_TYPE = 'CHECK' AND ENFORCED = 'YES') = 2
      AND (SELECT COUNT(*) FROM information_schema.TABLES
           WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('bookings','notifications')
             AND ENGINE = 'InnoDB') = 2
    THEN 'READY: Part 3 migration complete; start Flask'
    ELSE 'STOP: Migration is incomplete or schema differs; inspect the results'
END AS part3_status;
SHOW CREATE TABLE bookings;
SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('bookings','notifications');
