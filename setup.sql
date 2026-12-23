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

-- US 8.1 Part 7 - booking reminders (also in us81_part7_update.sql).
CREATE TABLE IF NOT EXISTS booking_reminders (
        id INT AUTO_INCREMENT PRIMARY KEY,
        booking_id INT NOT NULL,
        kind VARCHAR(10) NOT NULL,
        starts_at DATETIME NOT NULL,
        sent_at DATETIME NOT NULL,
        CONSTRAINT fk_reminder_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
        UNIQUE KEY uq_booking_reminder (booking_id, kind, starts_at)
) ENGINE=InnoDB;

-- US 8.1 Part 6 - notification category settings (also in us81_part6_update.sql).
CREATE TABLE IF NOT EXISTS notification_preferences (
        user_id INT NOT NULL,
        category VARCHAR(40) NOT NULL,
        enabled TINYINT(1) NOT NULL DEFAULT 1,
        updated_at DATETIME NOT NULL,
        PRIMARY KEY (user_id, category),
        CONSTRAINT fk_notification_pref_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT chk_notification_pref_enabled CHECK (enabled IN (0, 1))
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

-- Week 4 / US 5.3 Part 4: explicit rescheduling start times.
CREATE TABLE IF NOT EXISTS provider_reschedule_slots (
    id INT AUTO_INCREMENT PRIMARY KEY,
    provider_id INT NOT NULL,
    starts_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL,
    CONSTRAINT fk_reschedule_slot_provider FOREIGN KEY (provider_id) REFERENCES providers(id),
    CONSTRAINT chk_reschedule_slot_minute CHECK (SECOND(starts_at) = 0),
    UNIQUE KEY uq_reschedule_provider_start (provider_id, starts_at)
) ENGINE=InnoDB;

-- US 8.2 Part 1 - provider tracking (also in us82_part1_update.sql).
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

SHOW TABLES;
