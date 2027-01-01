USE local_service_finder_merged;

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
    status ENUM('pending','confirmed','declined') NOT NULL DEFAULT 'pending',
    decline_reason VARCHAR(500),
    created_at DATETIME NOT NULL,
    decided_at DATETIME,
    CONSTRAINT fk_booking_customer FOREIGN KEY (customer_id) REFERENCES users(id),
    CONSTRAINT fk_booking_provider FOREIGN KEY (provider_id) REFERENCES providers(id),
    CONSTRAINT fk_booking_service FOREIGN KEY (service_id) REFERENCES provider_services(id),
    CONSTRAINT chk_booking_decline CHECK (status <> 'declined' OR (decline_reason IS NOT NULL AND CHAR_LENGTH(TRIM(decline_reason)) > 0)),
    INDEX ix_booking_provider_status (provider_id, status),
    INDEX ix_booking_customer (customer_id)
) ENGINE=InnoDB;

SHOW TABLES;
