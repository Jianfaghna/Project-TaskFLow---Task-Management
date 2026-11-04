-- FILE | Menambahkan relasi label pada database TaskFlow yang sudah ada
USE `taskflow`;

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
