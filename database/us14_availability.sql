-- US 1.4: working days, hours and unavailable time. Safe to run more than once.
USE local_service_finder_merged;

-- One row per working day (0 = Monday ... 6 = Sunday). No row = day off.
CREATE TABLE IF NOT EXISTS provider_working_hours (
    provider_id INT NOT NULL,
    weekday     TINYINT NOT NULL,
    start_time  TIME NOT NULL,
    end_time    TIME NOT NULL,
    PRIMARY KEY (provider_id, weekday),
    CONSTRAINT chk_hours_day CHECK (weekday BETWEEN 0 AND 6),
    CONSTRAINT chk_hours_order CHECK (end_time > start_time),
    CONSTRAINT fk_hours_provider FOREIGN KEY (provider_id) REFERENCES providers(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Both times NULL = the whole day is unavailable.
CREATE TABLE IF NOT EXISTS provider_time_off (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    provider_id INT NOT NULL,
    off_date    DATE NOT NULL,
    start_time  TIME NULL,
    end_time    TIME NULL,
    INDEX ix_time_off (provider_id, off_date),
    CONSTRAINT chk_off_times CHECK ((start_time IS NULL AND end_time IS NULL)
        OR (start_time IS NOT NULL AND end_time IS NOT NULL AND end_time > start_time)),
    CONSTRAINT fk_off_provider FOREIGN KEY (provider_id) REFERENCES providers(id) ON DELETE CASCADE
) ENGINE=InnoDB;
