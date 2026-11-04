-- FILE | Nama dan warna yang dapat dipilih sendiri untuk label tugas
USE `taskflow`;
ALTER TABLE `task_label_assignments`
    ADD COLUMN IF NOT EXISTS `name` VARCHAR(40) NULL,
    ADD COLUMN IF NOT EXISTS `color` VARCHAR(12) NULL;
