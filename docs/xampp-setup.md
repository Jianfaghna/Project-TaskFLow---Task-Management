# TaskFlow dengan database XAMPP

Penggunaan MariaDB bawaan XAMPP sebagai database utama disetujui pada
**3 November 2026**. Perubahan terbatas pada engine, koneksi, dan pengoperasian
server; fitur MVP, ERD, nama/tipe kolom, serta aturan akses tetap sama.

## Menjalankan sehari-hari

1. Buka XAMPP Control Panel dan tekan **Start** pada baris **MySQL**.
2. Apache diperlukan untuk phpMyAdmin; server Flask melayani website TaskFlow.
3. Dari terminal PowerShell pada folder proyek, jalankan:

```powershell
.\Start-TaskFlow.ps1
```

4. Buka http://127.0.0.1:5000. Untuk melihat database, jalankan Apache dan buka
   http://localhost/phpmyadmin, lalu pilih database taskflow.
5. Setelah selesai, tekan Ctrl+C untuk menghentikan Flask. Database dikelola lewat
   XAMPP; hentikan hanya jika sudah tidak dipakai proyek lain.

## Koneksi dan akun

Flask menggunakan `127.0.0.1:3306`, database `taskflow`, akun database khusus
`taskflow_app`. Password koneksi tersimpan di `.env`. Akun ini berbeda dari akun
Member/Admin untuk Login website. Root hanya dipakai saat setup lokal.

Schema telah diimport manual melalui `sql/taskflow_schema.sql`. Saat konfigurasi
dipindah, users dan tasks masih kosong. Buat akun Member melalui Register. Untuk
Admin, aktifkan venv lalu jalankan:

```powershell
.\.venv\Scripts\python.exe -m flask --app app create-admin
```

Masukkan email, nama, serta password sendiri; tidak ada password Admin bersama.
Jika terminal VS Code tidak menerima input password tersembunyi, batalkan dengan
Ctrl+C lalu gunakan mode input biasa:

```powershell
.\.venv\Scripts\python.exe -m flask --app app create-admin --show-password
```

Pada mode ini, karakter password terlihat ketika diketik dan konfirmasi memakai
prompt `Ulangi password`. Password tetap di-hash sebelum disimpan; nilainya tidak
diberikan melalui argumen perintah. Tanpa flag tersebut, input tetap tersembunyi.

Data dan kredensial pada instalasi MySQL port 3307 tetap di server lama dan tidak
otomatis berlaku di XAMPP. Konfigurasi koneksi sebelumnya dicadangkan sebagai
`.env.before-xampp`, yang diabaikan Git.

Untuk konfigurasi ulang pada instalasi XAMPP lain setelah import SQL, tersedia:

```powershell
.\.venv\Scripts\python.exe -m tools.configure_xampp
.\.venv\Scripts\python.exe -m tools.configure_xampp --apply
```

Perintah pertama hanya memeriksa; kedua membuat akun koneksi bila belum ada dan
mengisi `.env`. Jika root XAMPP memiliki password, tambahkan `--ask-password`.
Helper mempertahankan SECRET_KEY, tidak mereset tabel, dan tidak mengganti password
akun database yang sudah ada. Restart Flask setelah konfigurasi berubah.

## Pemeriksaan perpindahan

- Server terdeteksi sebagai MariaDB 10.4.32, schema users/tasks sesuai model.
- Koneksi Flask menggunakan akun khusus dan port 3306 telah berhasil.
- CLI check-db/init-db/create-admin menerima MySQL maupun MariaDB.
- Launcher tidak lagi menyalakan MySQL terpisah dan tidak menghentikan XAMPP bersama.
- 14 pemeriksaan fondasi/konfigurasi lulus. Manual testing fitur pada XAMPP tetap
  dilakukan pengguna; hasil lama pada MySQL tidak dianggap sebagai retest MariaDB.

Saat menyiapkan hak akun ditemukan error 1034 pada tabel sistem `mysql.db`.
Setelah persetujuan tambahan, file tabel dicadangkan di folder lokal
`%LOCALAPPDATA%\TaskFlow\backups\`, indeks diperbaiki dengan QUICK, dan CHECK TABLE
menghasilkan OK. Tabel TaskFlow tidak menjadi target repair. Helper pemeliharaan
`tools/repair_xampp_privileges.py` tidak dipanggil oleh launcher/setup normal;
jangan menjalankannya sebagai langkah rutin.

Referensi kompatibilitas:
[SQLAlchemy MySQL/MariaDB](https://docs.sqlalchemy.org/en/20/dialects/mysql.html#mariadb-support).
