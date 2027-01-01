-- US 8.2 Part 1 - provider tracking tables.
-- Run once in MySQL Workbench against the same project database. Back up first.
-- Change USE only if config.py points to a different database.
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

-- Safe to rerun. Read-only check: expect 7 and 4 columns, and 2 InnoDB tables.
SHOW CREATE TABLE booking_tracking;
SHOW CREATE TABLE booking_destinations;
SELECT
    (SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_tracking'
        AND COLUMN_NAME IN ('booking_id','status','started_at','ended_at','provider_lat','provider_lng','location_updated_at')) AS tracking_columns,
    (SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='booking_destinations'
        AND COLUMN_NAME IN ('booking_id','latitude','longitude','updated_at')) AS destination_columns,
    (SELECT COUNT(*) FROM information_schema.TABLES
      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN ('booking_tracking','booking_destinations')
        AND ENGINE='InnoDB') AS innodb_tables;
