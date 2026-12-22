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

-- ============================================================
-- User Story 2.2 - Search with Suggestions
-- ============================================================

-- Service categories (plumbers, electricians...). Full browsing is User Story 2.1.
CREATE TABLE IF NOT EXISTS categories (
    category_id  INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name         VARCHAR(60) NOT NULL,
    icon         VARCHAR(10) NOT NULL DEFAULT '🛠️',
    is_active    TINYINT(1) NOT NULL DEFAULT 1,
    PRIMARY KEY (category_id),
    UNIQUE KEY uq_categories_name (name)
) ENGINE = InnoDB;

-- Service providers. Only 'approved' providers can be found by search (admin approval = User Story 9.1).
CREATE TABLE IF NOT EXISTS providers (
    provider_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    category_id      INT UNSIGNED NOT NULL,
    full_name        VARCHAR(100) NOT NULL,
    headline         VARCHAR(160) NOT NULL DEFAULT '',
    experience_years TINYINT UNSIGNED NOT NULL DEFAULT 0,
    location         VARCHAR(120) NOT NULL,
    rating           DECIMAL(2,1) NOT NULL DEFAULT 0.0,
    review_count     INT UNSIGNED NOT NULL DEFAULT 0,
    starting_price   DECIMAL(10,2) NULL,
    is_verified      TINYINT(1) NOT NULL DEFAULT 0,
    status           ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (provider_id),
    KEY idx_providers_name (full_name),
    KEY idx_providers_location (location),
    KEY idx_providers_category (category_id),
    CONSTRAINT fk_providers_category FOREIGN KEY (category_id)
        REFERENCES categories (category_id)
) ENGINE = InnoDB;

-- Services each provider offers (searched by keyword too).
CREATE TABLE IF NOT EXISTS provider_services (
    service_id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
    provider_id   INT UNSIGNED NOT NULL,
    service_name  VARCHAR(100) NOT NULL,
    price         DECIMAL(10,2) NULL,
    PRIMARY KEY (service_id),
    KEY idx_services_name (service_name),
    KEY idx_services_provider (provider_id),
    CONSTRAINT fk_services_provider FOREIGN KEY (provider_id)
        REFERENCES providers (provider_id) ON DELETE CASCADE
) ENGINE = InnoDB;
