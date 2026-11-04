# TaskFlow — Task Management System

TaskFlow adalah aplikasi web untuk merencanakan tugas, melacak progres, dan memantau deadline. Member mengelola tugas yang ditetapkan kepadanya. Admin dapat melihat seluruh tugas dan menetapkan pemilik tugas.

Pengguna bisa menambahkan label, checklist, deskripsi berformat, dan lampiran ke setiap tugas. Tugas dapat dilihat dalam bentuk Daftar atau Board dengan tiga status. Dashboard merangkum jumlah tugas, progres penyelesaian, dan keterlambatan.

Proyek ini dikembangkan secara mandiri sebagai portofolio **Full-Stack Web Development** dan **Software Quality Assurance**, dengan fokus pembelajaran untuk peran **Junior QA / Manual Software Tester**. Pengembangannya mencakup penyusunan requirements, system design, implementasi fitur, penyusunan test case, pencatatan defect, dan retest.

## Status proyek

**Implementasi fitur utama MVP tersedia. Pengujian manual menyeluruh masih perlu diselesaikan.**

Database utama menggunakan **MariaDB bawaan XAMPP pada port 3306**. Bukti Authentication sebelumnya berasal dari MySQL terpisah. Pengujian ulang fitur pada XAMPP dilakukan manual oleh pemilik proyek.

## Tampilan aplikasi

Screenshot di bawah diambil dari aplikasi dengan data contoh. Antarmuka memakai burgundy dengan permukaan krem hangat dan warna berbeda untuk setiap status.

### Dashboard

Pantau jumlah tugas, persentase selesai, deadline yang lewat, dan tugas terbaru dalam satu halaman.

![Dashboard TaskFlow dengan statistik, komposisi status, dan kartu tugas terbaru](artifacts/ui/current/dashboard.png)

### Board tugas

Cari atau filter tugas, lalu pindahkan kartu antara **To Do**, **In Progress**, dan **Done**.

![Board TaskFlow dengan tiga kolom status, filter, dan kartu tugas berwarna](artifacts/ui/current/board.png)

### Detail tugas

Buka satu kartu untuk melihat deskripsi, progres checklist, lampiran, deadline, dan pemiliknya.

![Detail tugas TaskFlow dengan deskripsi, label, checklist, dan informasi tugas](artifacts/ui/current/task-detail.png)

Untuk mencoba tampilannya, ikuti [panduan preview lokal](#preview-ui-tanpa-mysql).

## Fitur utama

| Fitur | Keterangan |
| --- | --- |
| Authentication | Register, Login, dan Logout menggunakan session |
| Task Management | Membuat, melihat, mengubah, dan menghapus tugas |
| Board dan Daftar | Tampilan tugas yang bisa ditukar, dengan drag-and-drop antarstatus di Board |
| Status tugas | To Do, In Progress, dan Done |
| Prioritas | Low, Medium, dan High |
| Deadline | Tanggal jatuh tempo dan penanda tugas terlambat |
| Search & Filter | Pencarian judul serta filter status, prioritas, keterlambatan, dan label |
| Label tugas | Beberapa label opsional per tugas untuk pengelompokan |
| Checklist dan deskripsi | Checklist per tugas serta deskripsi dengan subheading, tebal, miring, daftar, dan tautan |
| Lampiran | Satu file opsional saat tambah tugas, serta unggah, unduh, dan hapus di Detail Tugas. PNG, JPG, PDF, atau XLSX hingga 5 MB per file |
| Role-Based Access Control | Pembatasan akses untuk Admin dan Member |
| Dashboard | Total tugas, jumlah per status, persentase selesai, dan jumlah terlambat |

Dashboard dapat diperbarui tanpa memuat ulang halaman. Tugas dianggap terlambat jika deadline sebelum tanggal hari ini di **Asia/Jakarta** dan statusnya belum **Done**.

## Hak akses pengguna

| Akses | Member | Admin |
| --- | --- | --- |
| Mengelola tugas | Tugas yang ditetapkan kepadanya | Seluruh tugas |
| Membuat tugas | Untuk diri sendiri | Untuk diri sendiri atau pengguna lain |
| Mengubah pemilik tugas | Tidak | Ya |
| Melihat statistik | Tugas miliknya | Seluruh tugas |

Registrasi publik selalu menghasilkan akun Member. Akun Admin dibuat melalui perintah terminal; pengguna tidak dapat memilih role Admin pada form Register.

## Teknologi

| Bagian | Teknologi |
| --- | --- |
| Frontend | HTML, CSS, JavaScript, Bootstrap 5 |
| Backend | Python, Flask |
| Database | MariaDB bawaan XAMPP; koneksi kompatibel MySQL |
| ORM dan driver | SQLAlchemy, Flask-SQLAlchemy, PyMySQL |
| Authentication | Flask session, Werkzeug password hashing, Flask-WTF CSRF |
| Pengujian otomatis | Python unittest dan Node.js test runner |
| Pengujian manual | Test case dan defect log dalam Excel |
| API testing | Request HTTP langsung; Postman termasuk rencana pengujian manual |

Lingkungan saat ini: **Windows, Python 3.14, XAMPP dengan MariaDB 10.4.32**. MySQL 8.4.13 merupakan lingkungan awal sebelum perpindahan. Node.js hanya diperlukan untuk menjalankan pengujian JavaScript.

## Struktur proyek

~~~text
TaskFlow/
├── app.py                      # Entrypoint Flask dan pendaftaran modul
├── Start-TaskFlow.ps1           # Launcher lokal untuk XAMPP
├── taskflow/                    # Backend
│   ├── auth/                    # Register, Login, Logout, sesi, dan role
│   │   ├── api.py
│   │   ├── permissions.py
│   │   └── validation.py
│   ├── tasks/                   # CRUD, query, validasi, deskripsi, dan lampiran
│   │   ├── api.py
│   │   ├── queries.py
│   │   ├── validation.py
│   │   ├── description.py
│   │   └── attachments.py
│   ├── pages.py                 # Route HTML
│   ├── dashboard.py             # API statistik
│   ├── models.py                # Model SQLAlchemy
│   ├── config.py                # Konfigurasi .env
│   ├── extensions.py            # Inisialisasi SQLAlchemy dan CSRF
│   ├── commands.py              # Perintah Flask CLI
│   ├── responses.py             # Format respons JSON
│   └── errors.py                # Handler error HTTP dan database
├── templates/                   # HTML/Jinja, termasuk auth/ dan tasks/
├── static/
│   ├── css/app.css              # Palet, layout, dan animasi
│   ├── js/shared/               # Navigasi, dialog, sesi, dan request API
│   ├── js/tasks/                # Form, filter, Board, editor, dan lampiran
│   ├── js/dashboard.js          # Statistik dan kartu terbaru
│   └── vendor/                  # Bootstrap, font, dan Quill lokal
├── sql/                         # Schema awal dan migrasi database
├── tests/                       # Pengujian Python dan JavaScript
├── tools/                       # Preview, inspeksi schema, dan utilitas XAMPP
├── docs/                        # Panduan fitur, setup, dan pengujian
├── artifacts/                   # Bukti QA, lembar Excel, dan arsip desain
├── .env.example                 # Contoh konfigurasi
└── requirements.txt             # Dependency Python
~~~

### Menelusuri kode di VS Code

| Alur | Mulai dari |
| --- | --- |
| Login dan validasi | `templates/auth/login.html` → `static/js/shared/auth.js` → `taskflow/auth/api.py` |
| Filter dan Board | `templates/tasks/list.html` → `static/js/tasks/filters.js` dan `board.js` → `taskflow/tasks/queries.py` |
| Form dan Detail Tugas | `templates/tasks/form.html` dan `detail.html` → `static/js/tasks/` → `taskflow/tasks/api.py` |
| Dashboard | `templates/dashboard.html` → `static/js/dashboard.js` → `taskflow/dashboard.py` |

- Cari `FILE |` dengan **Ctrl+Shift+F** untuk melihat fungsi tiap file.
- Cari `BAGIAN |` dengan **Ctrl+F** untuk berpindah antarbagian dalam file aktif.
- Gunakan **Ctrl+Shift+O** untuk menuju fungsi atau class dalam file Python dan JavaScript.

## Database

Aplikasi menggunakan dua tabel utama serta tabel pendukung checklist dan label.

- **users**: identitas pengguna, email unik, password hash, role, dan waktu pembuatan.
- **tasks**: judul, deskripsi, status, prioritas, deadline, pemilik, pembuat, dan timestamp.
- **task_checklist_items** menyimpan teks dan status centang tiap langkah. Penghapusan tugas ikut menghapus langkah terkait. Progres checklist terpisah dari status tugas.
- **task_label_assignments** menyimpan nama dan warna label yang dipilih untuk setiap tugas.
- **task_attachments** menyimpan metadata file. File disimpan secara privat di `instance/attachments/`. Sertakan folder ini bersama database ketika membuat backup.

Pada tabel tasks, **owner_id** adalah pengguna yang mendapat tugas, sedangkan **created_by_id** adalah pengguna yang membuatnya. Keduanya merupakan foreign key ke users dengan aturan **RESTRICT**. Pemindahan pemilik tidak mengganti pembuat awal.

Timestamp audit disimpan dalam UTC. Statistik dihitung dari tabel tasks tanpa tabel statistik tambahan.

## Menjalankan secara lokal

Instruksi berikut menggunakan **PowerShell di Windows**. Unduh atau clone repository, lalu buka terminal pada folder proyek.

### 1. Siapkan Python dan dependency

~~~powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
~~~

### 2. Jalankan XAMPP dan import schema

Jalankan **Apache** dan **MySQL** pada XAMPP Control Panel. Buka **http://localhost/phpmyadmin**, pilih **Import**, lalu pilih **sql/taskflow_schema.sql** untuk instalasi baru.

Jika database `taskflow` sudah ada, impor [migrasi checklist](sql/taskflow_add_checklist.sql) untuk menambahkan tabel langkah pada instalasi tersebut.
Untuk menambahkan relasi label pada instalasi lama, impor juga [migrasi label](sql/taskflow_add_labels.sql).
Jika tabel label sudah dibuat sebelum fitur nama dan warna kustom, jalankan [migrasi label kustom untuk XAMPP](sql/taskflow_customize_labels.sql).
Untuk instalasi lama yang belum memiliki tabel lampiran, impor [migrasi lampiran](sql/taskflow_add_attachments.sql).

Untuk instalasi baru, buat akun koneksi aplikasi melalui tab SQL dengan akun yang berwenang:

~~~sql
CREATE USER 'taskflow_app'@'127.0.0.1'
  IDENTIFIED BY 'GANTI_DENGAN_PASSWORD_LOKAL';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, REFERENCES
  ON taskflow.* TO 'taskflow_app'@'127.0.0.1';
~~~

Gunakan password lokal sendiri. Hak CREATE dan REFERENCES diperlukan untuk membuat tabel awal. Aplikasi tidak perlu menggunakan akun root untuk kegiatan sehari-hari.

SQLAlchemy/PyMySQL mendukung MySQL dan MariaDB. Perubahan database ke XAMPP telah disetujui; requirements fitur dan struktur tabel dipertahankan.

### 3. Isi konfigurasi environment

Untuk instalasi baru, salin contoh konfigurasi:

~~~powershell
Copy-Item .env.example .env
~~~

Isi DB_HOST, DB_PORT, DB_NAME, DB_USER, dan DB_PASSWORD sesuai akun koneksi database. Konfigurasi XAMPP memakai **127.0.0.1:3306**, database **taskflow**, dan akun khusus **taskflow_app**. Akun koneksi database berbeda dari akun untuk Login website.

Buat secret key acak:

~~~powershell
python -c "import secrets; print(secrets.token_hex(32))"
~~~

Masukkan hasilnya ke SECRET_KEY dalam file .env. File ini berisi konfigurasi pribadi dan sudah diabaikan oleh Git. Pertahankan .env yang sudah terisi saat memperbarui checkout.

### 4. Buat tabel dan akun Admin

~~~powershell
python -m flask --app app check-db
python -m flask --app app init-db
python -m flask --app app create-admin
~~~

Perintah create-admin meminta nama, email, dan password secara interaktif. Data akun dan password Admin lokal tidak disertakan dalam repository.

Jika input password tersembunyi tidak bekerja pada terminal, gunakan **create-admin --show-password**. Mode ini menampilkan karakter password saat diketik; penyimpanan tetap menggunakan hash.

Perintah init-db membuat tabel yang belum ada; tidak melakukan migrasi, menghapus, atau mengubah struktur tabel yang sudah ada.

### 5. Jalankan aplikasi

~~~powershell
python -m flask --app app run
~~~

Buka **http://127.0.0.1:5000**. Pengunjung diarahkan ke halaman Login dan dapat membuat akun Member melalui Register. Tekan **Ctrl+C** untuk menghentikan server Flask.

### Launcher TaskFlow dengan XAMPP

Setelah MySQL di XAMPP aktif dan konfigurasi siap, jalankan:

~~~powershell
.\Start-TaskFlow.ps1
~~~

Launcher memeriksa koneksi database lalu menjalankan Flask. Launcher tidak menyalakan MySQL terpisah di port 3307. Lihat [panduan XAMPP](docs/xampp-setup.md).

Hentikan Flask dengan **Ctrl+C**. Kelola layanan database dari baris MySQL di XAMPP Control Panel.

## Preview UI tanpa MySQL

Untuk meninjau tampilan dengan data contoh:

~~~powershell
python -m tools.preview_ui
~~~

Buka **http://127.0.0.1:5051/dashboard** atau **http://127.0.0.1:5051/login**.

Preview bersifat baca-saja dan tidak menyimpan perubahan. Gunakan aplikasi asli pada port 5000 untuk menguji registrasi, login, serta penyimpanan tugas.

## Quality Assurance

Pengembangan mengikuti urutan **requirements → implementasi modul → pengujian → pencatatan defect → perbaikan → retest**.

Bukti pemeriksaan yang tersedia:

| Pemeriksaan | Hasil yang tercatat |
| --- | --- |
| Suite Python | 83 pengujian lulus setelah penataan folder |
| Suite JavaScript | 26 pengujian lulus setelah penataan folder |
| Authentication melalui HTTP/MySQL | 29 skenario lulus |
| Authentication melalui browser bawaan | 8 skenario diperiksa; satu gagal pada awalnya lalu lulus setelah perbaikan dan retest |
| Manual testing oleh pemilik proyek | 16 test case Authentication disiapkan; hasil manual belum dicatat dalam repository |

Suite Python mencakup database yang disimulasikan dan fixture SQLite. Bukti HTTP/MySQL dan browser Authentication berasal dari pengujian sebelumnya. Saat pindah ke XAMPP, 14 pemeriksaan fondasi/konfigurasi lulus dan struktur schema diperiksa. Hasil manual menyeluruh pada XAMPP dicatat secara terpisah.

Defect **DEF-AUTH-001** berkaitan dengan pesan konfirmasi password yang tidak terlihat. Perbaikan dan bukti retest tercatat pada [Defect Authentication](docs/defects-authentication.md).

**Pekerjaan pengujian yang masih diperlukan:** manual testing menyeluruh, alur CRUD/RBAC/statistik dengan data nyata, pengujian Postman, serta kompatibilitas Chrome dan Firefox.

Untuk menjalankan suite otomatis:

~~~powershell
python -m unittest discover -s tests -v
node --test tests/tasks_ui.test.cjs tests/dashboard_ui.test.cjs
python -m pip check
~~~

## Dokumentasi

- [Authentication](docs/authentication.md)
- [Task Management dan aturan akses](docs/task-management.md)
- [Dashboard dan statistik](docs/dashboard.md)
- [Design system](docs/design-system.md)
- [Status perbandingan dengan wireframe](docs/wireframe-review.md)
- [Setup XAMPP dan konfigurasi saat ini](docs/xampp-setup.md)
- [Schema SQL untuk import manual melalui phpMyAdmin](sql/taskflow_schema.sql)
- [Panduan import SQL dan pengaruh penggunaan XAMPP](docs/import-sql-xampp.md)
- [Panduan manual testing Authentication](docs/manual-authentication.md)
- [Defect Authentication dan bukti retest](docs/defects-authentication.md)
- [Lembar manual testing Excel](artifacts/qa/authentication/TaskFlow_Authentication_Manual.xlsx)

## Tujuan pembelajaran

Melalui TaskFlow, pengembang mempraktikkan penerjemahan requirements menjadi fitur, perancangan relasi database, implementasi kontrol akses, dan pengujian berbasis acceptance criteria.

Untuk portofolio QA, fokusnya adalah kemampuan menyusun skenario positif/negatif dan boundary value, membandingkan expected dengan actual result, menulis defect yang dapat direproduksi, serta melakukan retest setelah perbaikan.
