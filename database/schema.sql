-- ============================================================
-- Local Service Finder - User Story 10.1 (Secure Data & Consent)
-- For MySQL Workbench 8.0 CE / MySQL Server 8.0
-- Run the whole file: open it in Workbench and press the lightning bolt.
-- (The Flask app also runs this file automatically on start-up.)
-- ============================================================

CREATE DATABASE IF NOT EXISTS local_service_finder
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE local_service_finder;

-- Accounts. The password is stored only as a salted hash.
-- The phone number is stored encrypted (Fernet), never as plain text.
CREATE TABLE IF NOT EXISTS users (
    user_id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    full_name        VARCHAR(100) NOT NULL,
    email            VARCHAR(150) NOT NULL,
    phone_encrypted  VARCHAR(512) NULL,
    password_hash    VARCHAR(255) NOT NULL,
    role             ENUM('customer', 'provider', 'admin') NOT NULL DEFAULT 'customer',
    failed_attempts  TINYINT UNSIGNED NOT NULL DEFAULT 0,
    locked_until     DATETIME NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login_at    DATETIME NULL,
    PRIMARY KEY (user_id),
    UNIQUE KEY uq_users_email (email)
) ENGINE = InnoDB;

-- Current consent of each user (one row per user and consent type).
CREATE TABLE IF NOT EXISTS consents (
    consent_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id         INT UNSIGNED NOT NULL,
    consent_type    ENUM('privacy_policy', 'location') NOT NULL,
    is_granted      TINYINT(1) NOT NULL DEFAULT 0,
    policy_version  VARCHAR(10) NOT NULL,
    updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (consent_id),
    UNIQUE KEY uq_consent_user_type (user_id, consent_type),
    CONSTRAINT fk_consents_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE
) ENGINE = InnoDB;

-- Proof of consent: every grant / withdrawal is written here and never edited.
CREATE TABLE IF NOT EXISTS consent_history (
    history_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id         INT UNSIGNED NOT NULL,
    consent_type    ENUM('privacy_policy', 'location') NOT NULL,
    action          ENUM('granted', 'withdrawn') NOT NULL,
    policy_version  VARCHAR(10) NOT NULL,
    ip_address      VARCHAR(45) NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (history_id),
    KEY idx_history_user (user_id),
    CONSTRAINT fk_history_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE
) ENGINE = InnoDB;

-- Last shared location. Coordinates are encrypted and rounded before saving.
CREATE TABLE IF NOT EXISTS user_locations (
    location_id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id              INT UNSIGNED NOT NULL,
    latitude_encrypted   VARCHAR(512) NOT NULL,
    longitude_encrypted  VARCHAR(512) NOT NULL,
    saved_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (location_id),
    UNIQUE KEY uq_location_user (user_id),
    CONSTRAINT fk_location_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE
) ENGINE = InnoDB;

-- Security events (login, consent change, export...). No IP address or email is kept here.
-- When an account is deleted its rows disappear with it.
CREATE TABLE IF NOT EXISTS security_logs (
    log_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id     INT UNSIGNED NULL,
    event       VARCHAR(50) NOT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (log_id),
    KEY idx_logs_user (user_id),
    CONSTRAINT fk_logs_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE
) ENGINE = InnoDB;
