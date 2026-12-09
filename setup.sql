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
    );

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
SHOW TABLES;
