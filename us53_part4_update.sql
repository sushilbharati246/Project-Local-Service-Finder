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
SELECT CASE
    WHEN (SELECT COUNT(*) FROM information_schema.COLUMNS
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
    THEN 'READY: Part 4 migration complete; start Flask'
    ELSE 'STOP: Schema differs or Part 3 migration is missing; inspect the results'
END AS part4_status;
