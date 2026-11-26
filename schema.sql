-- MySQL Database Schema for Gym Management & WhatsApp Automation System
-- Matches SRS Section 4 with payment_mode & whatsapp_logs support

CREATE DATABASE IF NOT EXISTS gym_management
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE gym_management;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(15) NOT NULL,
    joining_date DATE NOT NULL,
    plan_duration INT NOT NULL COMMENT 'Duration in months: 1, 3, 6, 12',
    expiry_date DATE NOT NULL,
    status ENUM('Active', 'Inactive', 'Expired') NOT NULL DEFAULT 'Active',
    qr_token VARCHAR(64) UNIQUE NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    total_fee DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    amount DECIMAL(10, 2) NOT NULL,
    cash_paid DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    upi_paid DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    balance_due DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    payment_date DATE NULL,
    next_due_date DATE NOT NULL,
    promise_date DATE NULL,
    payment_mode ENUM('Cash', 'Counter UPI', 'Cash + UPI', 'Pending') NOT NULL DEFAULT 'Pending',
    status ENUM('Paid', 'Partial', 'Pending') NOT NULL DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_payments_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    date DATE NOT NULL,
    check_in_time TIME NOT NULL,
    check_in_method ENUM('QR', 'Manual') NOT NULL DEFAULT 'Manual',
    CONSTRAINT fk_attendance_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_date (user_id, date)
);

CREATE TABLE IF NOT EXISTS whatsapp_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    phone VARCHAR(15) NOT NULL,
    message_body TEXT NOT NULL,
    provider VARCHAR(32) NOT NULL,
    delivery_status VARCHAR(32) NOT NULL,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_wa_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
