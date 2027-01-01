-- US 8.1 Part 7 - automatic 24-hour booking reminders.
-- Run once in MySQL Workbench against the same project database. Back up first.
-- Change USE only if config.py points to a different database.
USE local_service_finder_merged;

-- One row per reminder that was sent: booking, kind ('24h') and the appointment time
-- it was for. The unique key stops a second reminder for the same appointment time,
-- and a rescheduled booking (new time) is reminded again. No existing data changes.
CREATE TABLE IF NOT EXISTS booking_reminders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    booking_id INT NOT NULL,
    kind VARCHAR(10) NOT NULL,
    starts_at DATETIME NOT NULL,
    sent_at DATETIME NOT NULL,
    CONSTRAINT fk_reminder_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
    UNIQUE KEY uq_booking_reminder (booking_id, kind, starts_at)
) ENGINE=InnoDB;

-- Safe to rerun. Read-only check: expect 5 columns and the unique key on 3 columns.
SHOW CREATE TABLE booking_reminders;
SELECT
    (SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_reminders'
        AND COLUMN_NAME IN ('id','booking_id','kind','starts_at','sent_at')) AS columns_found,
    (SELECT COUNT(*) FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_reminders'
        AND INDEX_NAME='uq_booking_reminder') AS unique_key_columns;
