-- FILE | Menambahkan checklist pada database TaskFlow yang sudah ada
USE `taskflow`;

-- BAGIAN | Tabel langkah dengan foreign key ke tugas induk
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
