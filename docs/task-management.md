# Modul Task Management

## Acuan

FR-TASK-001–008, FR-SF-001–004, FR-RBAC-002–005, BR-004–018, BR-020,
AC-TASK-001–010, AC-SF-001–005, dan AC-RBAC-001–006.
Endpoint, format respons, dan kode HTTP mengikuti API & System Flow Design v0.1.
Struktur dua tabel tetap sesuai ERD; modul ini tidak menambah atau mengubah kolom.

## Implementasi

Halaman tersedia pada `/tasks`, `/tasks/new`, `/tasks/{id}`, `/tasks/{id}/edit`,
dan `/admin/tasks`. Halaman daftar, detail, dan edit memakai query akses yang sama
dengan API. Pembacaan halaman dirender Flask; perubahan data dikirim JavaScript
sebagai JSON ke API. UI menggunakan Bootstrap 5 lokal, dengan tabel desktop dan
kartu mobile. Arahan visual pribadi terbaru diimplementasikan dan dicatat pada
`design-system.md`; referensi lengkap Wireframe v0.2 belum tersedia di workspace.

| Method | Endpoint | Respons sukses |
| --- | --- | --- |
| GET | `/api/tasks` | 200, `data.tasks` |
| GET | `/api/tasks/{id}` | 200, `data.task` |
| POST | `/api/tasks` | 201, `data.task` dan `data.redirect_url` |
| PATCH | `/api/tasks/{id}` | 200, `data.task` dan `data.redirect_url` |
| DELETE | `/api/tasks/{id}` | 204 tanpa body |
| GET | `/api/users` | 200, daftar minimal pengguna; hanya Admin |

Setiap mutasi memerlukan session login dan header `X-CSRFToken`.
Tanpa session sah, API memerlukan autentikasi kembali. CSRF yang gagal menghasilkan
403; pemeriksaan ini dapat terjadi sebelum pemeriksaan autentikasi pada mutasi.
Dengan token sah, JSON rusak/non-object mendapat 400 dan validasi field mendapat 422.

## Data dan aturan

Contoh POST Member:

```json
{
  "title": "Membuat laporan mingguan",
  "description": "Rangkum hasil pekerjaan",
  "status": "to_do",
  "priority": "medium",
  "due_date": "2026-11-10"
}
```

Judul wajib diisi, 3–120 karakter setelah trim. Deskripsi opsional, maksimal
1.000 karakter. Jika tidak dikirim, status `to_do`, prioritas `medium`, dan
deskripsi/deadline `null`. Enum status: `to_do`, `in_progress`, `done`.
Enum prioritas: `low`, `medium`, `high`. Perubahan langsung antarstatus diperbolehkan.

Editor deskripsi mengirim `description_delta` saat ada format. Nilainya berupa
daftar operasi Quill yang sudah dibatasi ke teks, subjudul, tebal, miring, daftar,
dan tautan HTTP/HTTPS. Kirim salah satu dari `description` atau `description_delta`
saat menyunting deskripsi. Respons tetap menyediakan `description` sebagai teks
biasa, serta `description_delta` untuk tugas berformat. Batas 1.000 karakter
dihitung dari isi teks editor.

Deadline menggunakan `YYYY-MM-DD` atau `null`. Tanggal lampau diperbolehkan.
Validasi kalender dan rentang mengikuti tipe DATE MySQL yang disetujui; tanggal
di luar rentang dukungan 1000-01-01 sampai 9999-12-31 ditolak sebagai 422.
Ini merupakan validasi tipe penyimpanan, bukan perubahan kolom atau pembatasan
deadline agar selalu di masa depan. [Referensi DATE MySQL](https://dev.mysql.com/doc/refman/8.4/en/datetime.html)

PATCH hanya mengubah field yang dikirim. `description: null` dan `due_date: null`
mengosongkan field tersebut. PATCH kosong ditolak. Seluruh field, termasuk calon
pemilik, divalidasi sebelum atribut tugas dimutasi. Field server seperti `id`,
`created_by_id`, `created_at`, dan `updated_at` tidak dapat ditulis melalui payload.
`updated_at` diperbarui ORM saat ada perubahan nyata; `created_at` tetap.

Overdue diturunkan dari deadline < tanggal hari ini di Asia/Jakarta dan status
bukan Done. Deadline hari ini, deadline kosong, dan tugas Done tidak overdue.
Mengembalikan tugas Done ke status belum selesai dapat mengaktifkan overdue lagi.
Timestamp audit tetap UTC di database dan ditampilkan dalam WIB pada halaman detail.

## Hak akses

- Member hanya melihat/mengubah/menghapus tugas dengan `owner_id` miliknya,
  termasuk tugas yang dibuat Admin untuk Member tersebut.
- POST Member menetapkan `owner_id` dan `created_by_id` ke akun aktif.
- Member yang mengirim `owner_id`, termasuk ID dirinya sendiri, mendapat 403.
- Admin dapat mengelola seluruh tugas. Jika owner tidak dikirim saat POST,
  tugas dibuat untuk dirinya sendiri. Admin dapat memilih akun terdaftar lain.
- Perubahan owner oleh Admin mempertahankan `created_by_id` dan `created_at`.
- Tugas tidak ada dan tugas Member lain sama-sama menghasilkan 404.
- `/api/users` dan `/admin/tasks` hanya dapat diakses Admin. Daftar pengguna
  hanya memuat ID, nama, dan email untuk pemilihan pemilik; bukan manajemen akun.

Form menampilkan pemilihan owner hanya untuk Admin. Aturan akses tetap diberlakukan
backend meskipun payload dikirim langsung melalui Postman atau URL dimanipulasi.

## Search dan filter

`search`, `status`, dan `priority` dapat dikombinasikan pada halaman daftar/API.
Semua kondisi menggunakan AND dan tetap dibatasi hak akses. Pencarian judul tidak
membedakan kapitalisasi. `%`, `_`, dan `/` diperlakukan sebagai teks literal
melalui escaping parameter LIKE. Input SQL tetap berupa bind parameter.
Urutan default waktu pembuatan terbaru, lalu ID terbesar sebagai penentu saat seri.
Filter enum yang tidak valid menghasilkan 422.

Hasil kosong menampilkan empty state. Jika filter/pencarian aktif, UI menyarankan
pengguna menyesuaikan kriterianya. Tombol Reset kembali ke daftar tanpa filter.

## Penghapusan

Tombol Hapus membuka dialog aplikasi (konfirmasi native sebagai fallback).
Batal tidak mengirim request. Konfirmasi
mengirim DELETE dengan CSRF dan mengarahkan pengguna ke daftar hanya jika server
menghasilkan 204. API DELETE yang sah menghapus permanen; konfirmasi merupakan
langkah UI, sehingga tidak ada field konfirmasi tambahan pada kontrak API.

## Hasil pengujian

Pada akhir modul Task Management, 61 pengujian Python lulus (14 fondasi,
23 autentikasi, 24 tugas) dan 7 pengujian JavaScript lulus. Hasil regresi terkini
tercantum pada README. Dependency dan sintaks JavaScript juga diperiksa.
Pengujian HTTP memakai simulasi session database; pengujian query memeriksa
SQL/parameter yang dikompilasi untuk MySQL. Pengujian JavaScript memakai DOM
pengganti, bukan browser nyata. Hasil ini belum membuktikan persistensi, transaksi,
collation pencarian, atau rendering browser sesungguhnya.

| Skenario | Acuan | Bukti yang tersedia | Integrasi MySQL/browser |
| --- | --- | --- | --- |
| Tambah dengan default dan owner Member | AC-TASK-001, 003 | HTTP 201 dan nilai hasil pada simulasi | Belum dijalankan |
| Batas judul/deskripsi, enum dan format tanggal | AC-TASK-002, 008 | Valid/invalid dan batas diuji | Belum dijalankan |
| Edit parsial dan penolakan patch tidak valid | AC-TASK-004 | HTTP 200/422 dan atribut tetap saat ditolak | Belum dijalankan |
| Batal/konfirmasi Hapus | AC-TASK-005, 006 | Controller JS tanpa request saat Batal; DELETE 204 | Belum dijalankan |
| Status Done dan buka kembali tugas terlambat | AC-TASK-007, 009, 010 | Nilai overdue berubah sesuai aturan | Belum dijalankan |
| Scope tugas Member dan akses ID pengguna lain | AC-RBAC-001, 002 | Scope SQL dan respons 404 pada simulasi | Belum dijalankan |
| Admin mengelola tugas dan memindahkan owner | AC-RBAC-003, 004 | Role, owner hasil, dan creator tetap diuji | Belum dijalankan |
| Member memanipulasi owner/fitur Admin | AC-RBAC-005, 006 | Request ditolak 403 | Belum dijalankan |
| Search/filter AND, urutan, dan empty state | AC-SF-001–005 | Kontrak SQL/parameter dan render template diuji | Belum dijalankan |
| CSRF, payload server, dan escaping HTML | NFR-002–005 | Penolakan mutasi dan escaping diuji | Belum dijalankan |

Tidak ada defect terbuka yang ditemukan dalam cakupan pemeriksaan otomatis.
Pemeriksaan rentang DATE ditambahkan setelah review batas tipe MySQL dan retest.

## Retest setelah MySQL tersedia

1. Gunakan dua Member dan satu Admin, lalu lakukan seluruh CRUD melalui browser/API.
2. Periksa default, timestamp, owner, creator, dan data tersimpan setelah refresh.
3. Manipulasi URL/payload Member untuk mencoba tugas pengguna lain dan endpoint Admin.
4. Pindahkan owner lewat Admin; pastikan pemilik lama kehilangan akses, pemilik baru
   mendapat akses, dan pembuat awal tetap sama.
5. Uji judul/deskripsi pada batas panjang, tanggal lampau/hari ini, Done, dan reopen.
6. Uji pencarian kapitalisasi berbeda, simbol `%`/`_`/`/`, serta kombinasi filter.
7. Batalkan Hapus lalu konfirmasikan; pastikan hanya aksi kedua menghapus data nyata.
8. Uji semua halaman pada Chrome/Firefox serta ukuran mobile, lalu bandingkan wireframe.
9. Cocokkan statistik setelah CRUD/hapus dengan isi MySQL. Modul Dashboard sudah
   diimplementasikan dan diuji dengan fixture; retest integrasi nyata masih diperlukan.
