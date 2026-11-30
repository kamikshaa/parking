-- MySQL Database Setup Script for Vehicle Parking Management System
-- Run this in MySQL Workbench or MySQL CLI before running Django migrations:
--   mysql -u root -p < database/schema.sql

CREATE DATABASE IF NOT EXISTS project_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE project_db;

-- Django's `python manage.py migrate` will automatically create all tables
-- (including `parking_parkingslot`, `parking_parkingrecord`, and `auth_user`)
-- and seed the 10 Bike Slots (B-01 to B-10), 10 Car Slots (C-01 to C-10),
-- and default admin account (admin / admin123).
