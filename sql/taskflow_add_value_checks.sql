-- FILE | Migrasi CHECK untuk database TaskFlow yang sudah ada

-- Terapkan sekali pada instalasi TaskFlow yang dibuat sebelum CHECK tersedia.
-- MariaDB memeriksa data yang sudah ada saat menambahkan constraint.
USE taskflow;
SET SESSION lock_wait_timeout = 5;

-- BAGIAN | Nilai role yang diizinkan
ALTER TABLE users
    ADD CONSTRAINT ck_users_role CHECK (role IN ('admin', 'member'));

-- BAGIAN | Nilai status dan prioritas yang diizinkan
ALTER TABLE tasks
    ADD CONSTRAINT ck_tasks_status CHECK (status IN ('to_do', 'in_progress', 'done')),
    ADD CONSTRAINT ck_tasks_priority CHECK (priority IN ('low', 'medium', 'high'));
