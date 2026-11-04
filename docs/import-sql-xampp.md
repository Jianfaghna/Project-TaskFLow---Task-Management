# Import struktur TaskFlow melalui phpMyAdmin

File `sql/taskflow_schema.sql` menyediakan tabel pengguna, tugas, dan checklist.
Untuk database yang sudah berjalan, impor [migrasi checklist](../sql/taskflow_add_checklist.sql)
untuk menambahkan tabel langkah.

## Langkah import manual

1. Jalankan **Apache** dan **MySQL** pada XAMPP Control Panel.
2. Buka http://localhost/phpmyadmin.
3. Pilih tab **Import** pada halaman utama phpMyAdmin.
4. Pilih file `sql/taskflow_schema.sql`, format SQL, lalu tekan **Import/Go**.
5. Refresh daftar database. Hasil yang diharapkan adalah database `taskflow`
   dengan tabel `users`, `tasks`, dan `task_checklist_items`.

File berisi `CREATE DATABASE` dan `USE taskflow`, sehingga tidak perlu membuat
database terlebih dahulu jika akun phpMyAdmin mempunyai izin CREATE DATABASE.
`IF NOT EXISTS` hanya melewati database/tabel yang sudah ada; tidak memperbaiki
atau memigrasikan struktur lama. Gunakan pada database baru atau yang strukturnya
sudah sesuai; file tidak menghapus tabel/data.

## Pengaruh terhadap aplikasi

Import pada XAMPP membuat database di server **MariaDB port 3306**. Penggunaan
XAMPP sebagai database utama disetujui pada 3 November 2026. Konfigurasi aplikasi
telah dialihkan ke port 3306. Server lama port 3307 menyimpan data secara terpisah
meskipun nama databasenya sama-sama taskflow.

Import ini tidak otomatis mengganti koneksi Flask, memindahkan akun/data tugas,
atau menyalakan server MySQL khusus. File hanya schema kosong: akun Admin/Member
lama tidak ikut disalin. Password hash tetap dibuat oleh aplikasi saat registrasi
atau pembuatan Admin, bukan ditulis sebagai password biasa pada tabel.

Penyesuaian setelah keputusan memakai XAMPP:

1. Menetapkan perubahan baseline engine dari MySQL menjadi MariaDB XAMPP.
2. Mengisi `.env` dengan port dan akun database XAMPP yang benar. Akun phpMyAdmin,
   akun koneksi Flask, dan akun Login website merupakan hal yang berbeda.
3. Pemeriksaan engine pada `taskflow/commands.py` sekarang menerima MySQL/MariaDB dan
   menampilkan jenis server yang sebenarnya pada `check-db`.
4. Menyesuaikan launcher agar memakai server XAMPP yang telah dijalankan,
   lalu memuat ulang Flask agar membaca konfigurasi baru.
5. Membuat akun aplikasi baru atau menyiapkan migrasi data bila akun lama harus
   dipertahankan, lalu melakukan retest pada engine yang dipilih.

SQL diimport manual oleh pengguna. Koneksi dan launcher telah disesuaikan; data
akun/tugas dari server lama tidak disalin. Lanjutkan dengan
[panduan XAMPP](xampp-setup.md) dan registrasi akun baru.

Referensi: [CREATE TABLE MariaDB](https://mariadb.com/docs/server/reference/sql-statements/data-definition/create/create-table)
dan [dukungan MariaDB pada SQLAlchemy](https://docs.sqlalchemy.org/en/20/dialects/mysql.html#mariadb-support).
