-- Local Service Finder: FULL schema + safe upgrade through US 8.2 Part 1.
-- For the existing local_service_finder_merged database or a fresh install.
-- Stop Flask and back up the database before executing this entire file.
-- Existing rows are retained: no DROP TABLE, DROP DATABASE or DELETE statements.
-- If your config.py uses another database, change the CREATE DATABASE and all USE
-- statements to match it. On unexpected team schema changes, stop at any error
-- or STOP verification result. Do not create a new database to hide the error.
-- Execute all statements in MySQL Workbench, not just the highlighted statement.

CREATE DATABASE IF NOT EXISTS local_service_finder_merged CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE local_service_finder_merged;

CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        full_name VARCHAR(120) NOT NULL,
        email VARCHAR(150) NOT NULL UNIQUE,
        phone VARCHAR(30),
        password_hash VARCHAR(255) NOT NULL,
        role VARCHAR(20) NOT NULL DEFAULT 'user',
        status VARCHAR(20) NOT NULL DEFAULT 'active',
        suspension_reason VARCHAR(255),
        created_at DATETIME NOT NULL
    );

CREATE TABLE IF NOT EXISTS providers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        category VARCHAR(80) NOT NULL,
        experience_years INTEGER NOT NULL DEFAULT 0,
        location VARCHAR(150),
        phone VARCHAR(30),
        verification_status VARCHAR(20) NOT NULL DEFAULT 'pending',
        rejection_reason VARCHAR(255),
        reviewed_by INTEGER,
        reviewed_at DATETIME,
        created_at DATETIME NOT NULL
    );

CREATE TABLE IF NOT EXISTS provider_documents (
        id INT AUTO_INCREMENT PRIMARY KEY,
        provider_id INTEGER NOT NULL,
        doc_type VARCHAR(20) NOT NULL,
        original_name VARCHAR(200) NOT NULL,
        stored_name VARCHAR(200) NOT NULL,
        uploaded_at DATETIME NOT NULL
    );

CREATE TABLE IF NOT EXISTS notifications (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        title VARCHAR(150) NOT NULL,
        message VARCHAR(500) NOT NULL,
        is_read INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL
    ) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS provider_services (
        id INT AUTO_INCREMENT PRIMARY KEY,
        provider_id INTEGER NOT NULL,
        name VARCHAR(120) NOT NULL,
        description VARCHAR(300),
        price INTEGER NOT NULL DEFAULT 0
    );

CREATE TABLE IF NOT EXISTS provider_media (
        id INT AUTO_INCREMENT PRIMARY KEY,
        provider_id INTEGER NOT NULL,
        kind VARCHAR(20) NOT NULL,
        stored_name VARCHAR(200) NOT NULL,
        caption VARCHAR(150),
        created_at DATETIME NOT NULL
    );

CREATE TABLE IF NOT EXISTS reviews (
        id INT AUTO_INCREMENT PRIMARY KEY,
        provider_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        rating INTEGER NOT NULL,
        comment VARCHAR(500),
        created_at DATETIME NOT NULL
    );
-- Week 3 / US 5.2: additive, preserves existing Week 1 and 2 data.
CREATE TABLE IF NOT EXISTS bookings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reference VARCHAR(24) NOT NULL UNIQUE,
    customer_id INT NOT NULL,
    provider_id INT NOT NULL,
    service_id INT NOT NULL,
    service_name VARCHAR(120) NOT NULL,
    price INT NOT NULL,
    service_date DATE NOT NULL,
    service_time TIME NOT NULL,
    address VARCHAR(255) NOT NULL,
    notes VARCHAR(1000),
    photo_name VARCHAR(200),
    photo_mime VARCHAR(30),
    photo_data MEDIUMBLOB,
    status ENUM('pending','confirmed','declined','cancelled') NOT NULL DEFAULT 'pending',
    decline_reason VARCHAR(500),
    cancellation_reason VARCHAR(500),
    cancelled_at DATETIME,
    created_at DATETIME NOT NULL,
    decided_at DATETIME,
    CONSTRAINT fk_booking_customer FOREIGN KEY (customer_id) REFERENCES users(id),
    CONSTRAINT fk_booking_provider FOREIGN KEY (provider_id) REFERENCES providers(id),
    CONSTRAINT fk_booking_service FOREIGN KEY (service_id) REFERENCES provider_services(id),
    CONSTRAINT chk_booking_decline_required CHECK (status <> 'declined' OR (decline_reason IS NOT NULL AND CHAR_LENGTH(TRIM(decline_reason)) > 0)),
    CONSTRAINT chk_booking_cancel_required CHECK (status <> 'cancelled' OR (cancellation_reason IS NOT NULL AND CHAR_LENGTH(TRIM(cancellation_reason)) > 0 AND cancelled_at IS NOT NULL)),
    INDEX ix_booking_provider_status (provider_id, status),
    INDEX ix_booking_customer (customer_id)
) ENGINE=InnoDB;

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
SET @lsf_part3_ready = (
    (SELECT COLUMN_TYPE FROM information_schema.COLUMNS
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
);
SELECT IF(@lsf_part3_ready, 'READY: Part 3 schema verified', 'STOP: Part 3 migration incomplete or schema differs') AS part3_status;
SHOW CREATE TABLE bookings;
SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('bookings','notifications');


-- US 5.3 Part 4 — additive rescheduling-slot source.
-- Run after us53_part3_update.sql against the same project database.
-- Back up first. Change USE only if config.py points to a different database.
USE local_service_finder_merged;

-- Exact provider-published future start times, not the US 1.4 weekly schedule.
-- No made-up availability and no changes to existing bookings or provider data.
CREATE TABLE IF NOT EXISTS provider_reschedule_slots (
    id INT AUTO_INCREMENT PRIMARY KEY,
    provider_id INT NOT NULL,
    starts_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL,
    CONSTRAINT fk_reschedule_slot_provider FOREIGN KEY (provider_id) REFERENCES providers(id),
    CONSTRAINT chk_reschedule_slot_minute CHECK (SECOND(starts_at) = 0),
    UNIQUE KEY uq_reschedule_provider_start (provider_id, starts_at)
) ENGINE=InnoDB;

-- Safe to rerun. Check the structure if an existing table has the same name.
SHOW CREATE TABLE provider_reschedule_slots;
SET @lsf_part4_ready = (
    (SELECT COUNT(*) FROM information_schema.COLUMNS
          WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='provider_reschedule_slots'
            AND COLUMN_NAME IN ('id','provider_id','starts_at','created_at')) = 4
      AND (SELECT COUNT(*) FROM information_schema.STATISTICS
           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='provider_reschedule_slots'
             AND INDEX_NAME='uq_reschedule_provider_start' AND NON_UNIQUE=0
             AND ((SEQ_IN_INDEX=1 AND COLUMN_NAME='provider_id')
                  OR (SEQ_IN_INDEX=2 AND COLUMN_NAME='starts_at'))) = 2
      AND (SELECT COUNT(*) FROM information_schema.TABLES
           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='provider_reschedule_slots' AND ENGINE='InnoDB') = 1
      AND (SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
           WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='provider_reschedule_slots'
             AND CONSTRAINT_NAME='fk_reschedule_slot_provider' AND CONSTRAINT_TYPE='FOREIGN KEY') = 1
      AND (SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
           WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='provider_reschedule_slots'
             AND CONSTRAINT_NAME='chk_reschedule_slot_minute' AND CONSTRAINT_TYPE='CHECK' AND ENFORCED='YES') = 1
      AND (SELECT COUNT(*) FROM information_schema.COLUMNS
           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='bookings'
             AND COLUMN_NAME IN ('cancellation_reason','cancelled_at')) = 2
);
SELECT IF(@lsf_part4_ready, 'READY: Part 4 schema verified', 'STOP: Part 4 schema differs or Part 3 migration is missing') AS part4_status;

-- Final combined result: both migrations must be ready.
SELECT IF(@lsf_part3_ready AND @lsf_part4_ready,
    'READY: Database updated through US 5.3 Part 4',
    'STOP: Schema verification failed; check the migration messages') AS final_status;
SHOW TABLES;


-- US 8.1 Part 6 - notification category settings.
-- Additive: one new table, no changes to existing rows or tables.
-- One row per account and category, written when the account saves its settings.
-- No row means the category is on, so existing accounts keep receiving every alert.
USE local_service_finder_merged;

CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id INT NOT NULL,
    category VARCHAR(40) NOT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    updated_at DATETIME NOT NULL,
    PRIMARY KEY (user_id, category),
    CONSTRAINT fk_notification_pref_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT chk_notification_pref_enabled CHECK (enabled IN (0, 1))
) ENGINE=InnoDB;

-- Safe to rerun. Verify before starting Flask.
SHOW CREATE TABLE notification_preferences;
SET @lsf_part6_ready = (
    (SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='notification_preferences'
        AND COLUMN_NAME IN ('user_id','category','enabled','updated_at')) = 4
      AND (SELECT COUNT(*) FROM information_schema.STATISTICS
           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='notification_preferences'
             AND INDEX_NAME='PRIMARY') = 2
      AND (SELECT COUNT(*) FROM information_schema.TABLES
           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='notification_preferences' AND ENGINE='InnoDB') = 1
      AND (SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
           WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='notification_preferences'
             AND CONSTRAINT_NAME='fk_notification_pref_user' AND CONSTRAINT_TYPE='FOREIGN KEY') = 1
);
SELECT IF(@lsf_part6_ready, 'READY: Part 6 schema verified', 'STOP: Part 6 table missing or different') AS part6_status;

-- Final combined result: every migration must be ready.
SELECT IF(@lsf_part3_ready AND @lsf_part4_ready AND @lsf_part6_ready,
    'READY: Database updated through US 8.1 Part 6',
    'STOP: Schema verification failed; check the migration messages') AS final_status_part6;
SHOW TABLES;

-- US 8.1 Part 7 - automatic 24-hour booking reminders.
-- Additive: one new table, no changes to existing rows or tables.
-- One row per reminder that was sent: booking, kind ('24h') and the appointment time
-- it was for. The unique key stops a second reminder for the same appointment time,
-- and a rescheduled booking (new time) is reminded again.
USE local_service_finder_merged;

CREATE TABLE IF NOT EXISTS booking_reminders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    booking_id INT NOT NULL,
    kind VARCHAR(10) NOT NULL,
    starts_at DATETIME NOT NULL,
    sent_at DATETIME NOT NULL,
    CONSTRAINT fk_reminder_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
    UNIQUE KEY uq_booking_reminder (booking_id, kind, starts_at)
) ENGINE=InnoDB;

-- Safe to rerun. Verify before starting Flask.
SHOW CREATE TABLE booking_reminders;
SET @lsf_part7_ready = (
    (SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_reminders'
        AND COLUMN_NAME IN ('id','booking_id','kind','starts_at','sent_at')) = 5
      AND (SELECT COUNT(*) FROM information_schema.STATISTICS
           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_reminders'
             AND INDEX_NAME='uq_booking_reminder' AND NON_UNIQUE=0) = 3
      AND (SELECT COUNT(*) FROM information_schema.TABLES
           WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_reminders' AND ENGINE='InnoDB') = 1
      AND (SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
           WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='booking_reminders'
             AND CONSTRAINT_NAME='fk_reminder_booking' AND CONSTRAINT_TYPE='FOREIGN KEY') = 1
);
SELECT IF(@lsf_part7_ready, 'READY: Part 7 schema verified', 'STOP: Part 7 table missing or different') AS part7_status;

-- Final combined result: every migration must be ready.
SELECT IF(@lsf_part3_ready AND @lsf_part4_ready AND @lsf_part6_ready AND @lsf_part7_ready,
    'READY: Database updated through US 8.1 Part 7',
    'STOP: Schema verification failed; check the migration messages') AS final_status_part7;
SHOW TABLES;

-- US 8.2 Part 1 - provider tracking tables.
-- Additive: two new tables, no changes to existing rows or tables.
USE local_service_finder_merged;

-- One tracking session per booking: status, start/end time and the provider's latest
-- position (cleared when tracking ends). Additive: no existing table or row changes.
CREATE TABLE IF NOT EXISTS booking_tracking (
    booking_id INT NOT NULL PRIMARY KEY,
    status ENUM('travelling','arrived','stopped') NOT NULL DEFAULT 'travelling',
    started_at DATETIME NOT NULL,
    ended_at DATETIME NULL,
    provider_lat DECIMAL(9,6) NULL,
    provider_lng DECIMAL(9,6) NULL,
    location_updated_at DATETIME NULL,
    CONSTRAINT fk_tracking_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
    CONSTRAINT chk_tracking_lat CHECK (provider_lat IS NULL OR provider_lat BETWEEN -90 AND 90),
    CONSTRAINT chk_tracking_lng CHECK (provider_lng IS NULL OR provider_lng BETWEEN -180 AND 180),
    CONSTRAINT chk_tracking_pair CHECK ((provider_lat IS NULL) = (provider_lng IS NULL))
) ENGINE=InnoDB;

-- The customer's destination (where the provider is travelling to), one per booking.
CREATE TABLE IF NOT EXISTS booking_destinations (
    booking_id INT NOT NULL PRIMARY KEY,
    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,
    updated_at DATETIME NOT NULL,
    CONSTRAINT fk_destination_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
    CONSTRAINT chk_destination_lat CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT chk_destination_lng CHECK (longitude BETWEEN -180 AND 180)
) ENGINE=InnoDB;

-- Safe to rerun. Verify before starting Flask.
SHOW CREATE TABLE booking_tracking;
SHOW CREATE TABLE booking_destinations;
SET @lsf_part82_1_ready = (
    (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_tracking'
        AND COLUMN_NAME IN ('booking_id','status','started_at','ended_at','provider_lat','provider_lng','location_updated_at')) = 7
    AND (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_destinations'
        AND COLUMN_NAME IN ('booking_id','latitude','longitude','updated_at')) = 4
    AND (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()
        AND TABLE_NAME IN ('booking_tracking','booking_destinations') AND ENGINE='InnoDB') = 2
);
SELECT IF(@lsf_part82_1_ready, 'READY: US 8.2 Part 1 schema verified', 'STOP: Tracking tables missing or different') AS us82_part1_status;

SELECT IF(@lsf_part3_ready AND @lsf_part4_ready AND @lsf_part6_ready AND @lsf_part7_ready AND @lsf_part82_1_ready,
    'READY: Database updated through US 8.2 Part 1',
    'STOP: Schema verification failed; check the migration messages') AS final_status_us82_part1;
SHOW TABLES;
