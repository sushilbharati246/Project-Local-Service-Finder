-- Week 1 / US 1.1 - Register & Log In (Phone/Email)
-- Run once in MySQL Workbench after selecting local_service_finder_merged.
-- Existing users remain verified; new registrations are unverified until OTP confirmation.
ALTER TABLE users
    MODIFY COLUMN email VARCHAR(150) NULL,
    ADD COLUMN is_verified TINYINT(1) NOT NULL DEFAULT 1,
    ADD COLUMN failed_login_attempts INT NOT NULL DEFAULT 0,
    ADD COLUMN locked_until DATETIME NULL;
