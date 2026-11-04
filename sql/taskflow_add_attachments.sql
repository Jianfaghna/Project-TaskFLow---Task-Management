-- FILE | Tabel metadata lampiran untuk database TaskFlow yang sudah ada
USE `taskflow`;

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
