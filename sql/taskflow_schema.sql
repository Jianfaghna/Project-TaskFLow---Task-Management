-- FILE | Schema awal database TaskFlow

-- TaskFlow - schema awal sesuai ERD dan models.py
-- Untuk import manual melalui phpMyAdmin (MySQL / MariaDB XAMPP).
-- File ini hanya membuat struktur, tidak menyalin akun atau data tugas.
-- CREATE IF NOT EXISTS tidak memperbarui struktur tabel yang sudah ada.
-- Tidak ada DROP, TRUNCATE, atau perubahan akun server pada file ini.

SET NAMES utf8mb4;
SET time_zone = '+00:00';

-- BAGIAN | Database dan collation
CREATE DATABASE IF NOT EXISTS `taskflow`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE `taskflow`;

-- BAGIAN | Akun dan role pengguna
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `full_name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(254) NOT NULL,
    `password_hash` VARCHAR(255) NOT NULL,
    `role` VARCHAR(10) NOT NULL DEFAULT 'member',
    `created_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_users_email` (`email`),
    CONSTRAINT `ck_users_role` CHECK (`role` IN ('admin', 'member'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- BAGIAN | Tugas, batas nilai, dan relasi pengguna
CREATE TABLE IF NOT EXISTS `tasks` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `title` VARCHAR(120) NOT NULL,
    `description` TEXT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'to_do',
    `priority` VARCHAR(10) NOT NULL DEFAULT 'medium',
    `due_date` DATE NULL,
    `owner_id` INT UNSIGNED NOT NULL,
    `created_by_id` INT UNSIGNED NOT NULL,
    `created_at` DATETIME NOT NULL,
    `updated_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    KEY `ix_tasks_owner_id` (`owner_id`),
    KEY `ix_tasks_created_by_id` (`created_by_id`),
    CONSTRAINT `ck_tasks_status` CHECK (`status` IN ('to_do', 'in_progress', 'done')),
    CONSTRAINT `ck_tasks_priority` CHECK (`priority` IN ('low', 'medium', 'high')),
    CONSTRAINT `fk_tasks_owner_id_users`
        FOREIGN KEY (`owner_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_tasks_created_by_id_users`
        FOREIGN KEY (`created_by_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- BAGIAN | Checklist tugas dan penghapusan otomatis bersama tugas induk
CREATE TABLE IF NOT EXISTS `task_checklist_items` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `task_id` INT UNSIGNED NOT NULL,
    `text` VARCHAR(200) NOT NULL,
    `completed` BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (`id`),
    KEY `ix_task_checklist_items_task_id` (`task_id`),
    CONSTRAINT `fk_checklist_items_task`
        FOREIGN KEY (`task_id`) REFERENCES `tasks` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- BAGIAN | Relasi beberapa label pada satu tugas
CREATE TABLE IF NOT EXISTS `task_label_assignments` (
    `task_id` INT UNSIGNED NOT NULL,
    `label_key` VARCHAR(24) NOT NULL,
    `name` VARCHAR(40) NULL,
    `color` VARCHAR(12) NULL,
    PRIMARY KEY (`task_id`, `label_key`),
    KEY `ix_task_label_assignments_label_key` (`label_key`),
    CONSTRAINT `fk_task_label_assignments_task`
        FOREIGN KEY (`task_id`) REFERENCES `tasks` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- BAGIAN | Metadata lampiran privat
CREATE TABLE IF NOT EXISTS `task_attachments` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `task_id` INT UNSIGNED NOT NULL,
    `uploaded_by_id` INT UNSIGNED NOT NULL,
    `filename` VARCHAR(200) NOT NULL,
    `storage_key` VARCHAR(32) NOT NULL,
    `content_type` VARCHAR(100) NOT NULL,
    `size_bytes` INT UNSIGNED NOT NULL,
    `uploaded_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_task_attachments_storage_key` (`storage_key`),
    KEY `ix_task_attachments_task_id` (`task_id`),
    KEY `ix_task_attachments_uploaded_by_id` (`uploaded_by_id`),
    CONSTRAINT `fk_attachments_task` FOREIGN KEY (`task_id`) REFERENCES `tasks` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_attachments_uploader` FOREIGN KEY (`uploaded_by_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Aturan aplikasi (dipertahankan sebagai VARCHAR sesuai ERD):
-- role: admin, member
-- status: to_do, in_progress, done
-- priority: low, medium, high
-- Email dinormalisasi lowercase oleh aplikasi sebelum disimpan.
-- Timestamp created_at/updated_at diisi oleh SQLAlchemy dalam UTC.
-- Password harus di-hash oleh Werkzeug, bukan plaintext / MD5 / SHA2 SQL.
-- Tidak ada akun Admin bawaan di dalam file schema ini.
