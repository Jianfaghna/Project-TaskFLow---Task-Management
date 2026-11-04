# Modul Authentication

## Acuan dan batas implementasi

Implementasi mengikuti FR-AUTH-001–005, BR-001–003, FR-RBAC-001,
AC-AUTH-001–007, NFR-001–005, dan API & System Flow Design v0.1.
Rincian aturan autentikasi ditemukan pada lampiran PRD berlabel v0.2 di chat
penyusunan PRD; versi tersebut mencantumkan v1.0 sebagai baseline setelah persetujuan.
Stack, ruang lingkup, dan dua tabel database dipertahankan.

Pembaruan 3 November 2026: engine database utama dialihkan ke MariaDB XAMPP
port 3306 atas persetujuan pengguna. Dua tabel dan aturan Authentication tetap.
Hasil HTTP/browser yang dicatat di bawah berasal dari MySQL sebelumnya; retest
fitur pada XAMPP dilakukan manual oleh pengguna.

Field Register adalah `full_name`, `email`, `password`, `confirm_password`.
Nama wajib diisi dan maksimal 100 karakter setelah trim. Email harus valid secara
sintaks, maksimal 254 karakter, dinormalisasi ke huruf kecil, dan unik. Validasi
email tidak melakukan verifikasi DNS atau mengirim email. Password minimal
8 karakter dan harus cocok dengan konfirmasi; spasi dalam password dipertahankan.
Role dari request publik ditolak. Akun yang berhasil dibuat memiliki role `member`.
Registrasi tidak langsung membuat sesi login; pengguna diarahkan ke Login.

UI menyediakan field dan navigasi autentikasi dari PRD dengan Bootstrap 5.
Arahan visual pribadi terbaru diterapkan pada 2 November 2026; lihat `design-system.md`.
Detail Wireframe v0.2 belum tersedia di workspace untuk perbandingan visual.
Dashboard sesudah login kini dilengkapi statistik; implementasi dan pemeriksaannya
dicatat terpisah di `docs/dashboard.md`.

## Endpoint dan respons

| Method | Endpoint | Hasil utama |
| --- | --- | --- |
| POST | `/api/auth/register` | 201 akun Member dibuat; 409 email sudah dipakai; 422 validasi gagal |
| POST | `/api/auth/login` | 200 login berhasil; 401 kredensial tidak sesuai; 422 input tidak valid |
| POST | `/api/auth/logout` | 200 session browser dihapus; memerlukan login dan CSRF |
| GET | `/api/auth/me` | 200 informasi akun aktif; 401 jika belum login |

Setiap POST memerlukan JSON object dan header `X-CSRFToken` yang sah.
CSRF gagal menghasilkan 403, termasuk jika pemeriksaan tersebut terjadi sebelum
validasi login/input. Dengan token sah, format JSON salah menghasilkan 400.
Error API menggunakan `success: false` dan object `error` berisi `code`, `message`,
serta `fields` untuk kesalahan field. Kesalahan internal menghasilkan 500 dengan
pesan umum tanpa detail SQL, password, atau konfigurasi koneksi.

Contoh Register:

```json
{
  "full_name": "Member Demo",
  "email": "member.demo@example.com",
  "password": "password-uji-123",
  "confirm_password": "password-uji-123"
}
```

Respons sukses memakai `success`, `message`, dan `data`. `data.user` hanya memuat
`id`, `full_name`, `email`, `role`, dan `created_at`. Password/hash tidak dikirim.
Login juga mengirim `data.csrf_token` baru dan `data.redirect_url` ke `/dashboard`.

## Session dan CSRF

Flask menggunakan cookie session bertanda tangan sesuai desain. Session menyimpan
`user_id` dan token CSRF, sedangkan data akun/role dibaca kembali dari database.
Login sukses membersihkan session anonim dan membuat token CSRF baru. Token lama
tidak dapat digunakan untuk Logout. Logout menghapus session pada browser.

Halaman terlindungi mengarahkan pengunjung ke `/login`; API terlindungi merespons
401. Pemeriksaan role Admin dilakukan di backend melalui decorator yang dapat
digunakan kembali pada modul berikutnya. Halaman/API menggunakan `Cache-Control:
no-store`. Cookie menggunakan `HttpOnly` dan `SameSite=Lax`; aktifkan
`SESSION_COOKIE_SECURE=true` jika aplikasi dijalankan melalui HTTPS.

Untuk Postman: ambil GET `/login`, gunakan cookie jar yang sama, ambil token dari
meta `csrf-token`, lalu kirim sebagai `X-CSRFToken` pada POST. Setelah Login,
gunakan token baru dari response Login atau GET `/api/auth/me`.

## Test execution

Pada akhir implementasi autentikasi, 37 pengujian gabungan lulus: 14 fondasi dan
23 autentikasi. Hasil regresi terkini dicatat pada README. Pengujian autentikasi
memakai Flask test client dengan session database yang disimulasikan. Hasil ini
tidak membuktikan penyimpanan atau transaksi nyata pada MySQL.

| ID | Acuan | Skenario | Bukti otomatis | Uji MySQL/browser |
| --- | --- | --- | --- | --- |
| TC-AUTH-001 | AC-AUTH-001, BR-002 | Register valid menghasilkan Member dan hash password | Lulus dengan simulasi database | Lulus HTTP/MySQL dan Register browser |
| TC-AUTH-002 | AC-AUTH-002, BR-001 | Email duplikat dengan variasi kapitalisasi | Lulus, termasuk simulasi konflik saat commit | Lulus HTTP/MySQL dan browser; race nyata belum diuji |
| TC-AUTH-003 | AC-AUTH-003, BR-003 | Wajib isi, format email, batas password, konfirmasi | Lulus | Lulus HTTP/MySQL; error konfirmasi browser diperbaiki dan retest |
| TC-AUTH-004 | AC-AUTH-004 | Login sukses, sesi baru, akses Dashboard | Lulus dengan simulasi database | Member/Admin lulus HTTP; Member lulus browser + reload |
| TC-AUTH-005 | AC-AUTH-005 | Email tak terdaftar/password salah memberi pesan sama | Lulus | Lulus HTTP; password salah lulus browser |
| TC-AUTH-006 | AC-AUTH-006 | Logout lalu akses halaman/API terlindungi | Lulus | Lulus HTTP; Logout browser dilakukan pengguna nanti |
| TC-AUTH-007 | AC-AUTH-007 | Akses tanpa login mendapat redirect/401 | Lulus | Lulus HTTP; retest Chrome/Firefox oleh pengguna |
| TC-AUTH-008 | FR-RBAC-001 | Manipulasi role Admin dan field server pada Register | Lulus, request ditolak | Lulus HTTP/MySQL |
| TC-AUTH-009 | NFR-003 | CSRF hilang, salah, beda session, kedaluwarsa, token sebelum login | Lulus, 403 | Lulus HTTP kecuali skenario waktu kedaluwarsa belum diuji nyata |
| TC-AUTH-010 | NFR-004–005 | Nama mengandung HTML dan error database | Lulus, escaping/pesan umum | Belum dijalankan |
| TC-AUTH-011 | PRD 3.2 | Inisialisasi Admin tanpa mempromosikan akun yang ada | Lulus dengan simulasi database | Belum dijalankan |

Pada pemeriksaan nyata ditemukan DEF-AUTH-001: feedback konfirmasi password tidak
terlihat karena wrapper input memutus selector sibling Bootstrap. Perbaikan CSS
menampilkan feedback yang memiliki teks; retest browser lulus. Bukti dan hasil
29 skenario HTTP/MySQL serta 8 skenario browser ada pada `artifacts/qa/authentication/`.
Pengujian tambahan dihentikan atas arahan pengguna, yang akan menjalankan pengujian
manual sendiri menggunakan lembar terpisah dengan status awal Belum diuji.
Lihat [panduan manual](manual-authentication.md). Tidak ada defect produk terbuka
yang sudah teridentifikasi dalam cakupan ini; ini bukan klaim seluruh aplikasi lulus.

## Verifikasi lanjutan setelah MySQL siap

1. Isi konfigurasi DB lokal, jalankan `check-db` dan `init-db`.
2. Register akun baru melalui browser; periksa role dan hash di tabel users.
3. Ulangi Register dengan kapitalisasi email berbeda; pastikan tidak ada akun kedua.
4. Login, buka Dashboard, lalu Logout dan coba akses URL Dashboard/API akun aktif.
5. Jalankan skenario validasi dan CSRF melalui Postman dengan cookie jar aktif.
6. Buat Admin melalui `create-admin`, lalu pastikan dapat Login sebagai Admin.
7. Uji UI pada Chrome dan Firefox serta ukuran desktop/mobile.
8. Bandingkan detail tampilan dengan Wireframe v0.2 ketika referensinya tersedia.

Proteksi CSRF menggunakan Flask-WTF; lihat [dokumentasi CSRF resmi](https://flask-wtf.readthedocs.io/en/1.2.x/csrf/).
