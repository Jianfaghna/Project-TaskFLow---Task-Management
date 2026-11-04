# Pengujian manual Authentication

Pengujian berikut dijalankan oleh pemilik proyek. Kolom Actual Result dan status
manual dimulai kosong/Belum diuji, terpisah dari pemeriksaan yang sudah dijalankan
asisten. Temuan dan hasil sebelumnya dipertahankan sebagai riwayat, bukan hasil
pengujian manual pengguna.

## Mulai dari satu alur

1. Jalankan **MySQL** di XAMPP, lalu `.\Start-TaskFlow.ps1` dari folder proyek.
2. Buka http://127.0.0.1:5000 di Chrome atau Firefox. Port 5051 adalah preview
   desain; jangan gunakan preview untuk menguji penyimpanan data.
3. Buka [lembar Excel](../artifacts/qa/authentication/TaskFlow_Authentication_Manual.xlsx),
   tab **Manual Authentication**, mulai dari MAN-AUTH-001.
4. Siapkan satu email uji yang belum dipakai, misalnya `manual.member01@example.com`.
   Tentukan password uji sendiri (minimal 8 karakter). Pakai akun tersebut untuk
   skenario berikutnya; pada pengulangan registrasi gunakan email baru.
5. Jalankan langkah, bandingkan hasil aktual dengan Expected Result. Isi Actual
   Result dengan apa yang terlihat, lalu pilih Pass/Fail/Blocked. Jangan menulis
   password atau cookie session pada laporan/screenshot.
6. Jika Fail, buat ID seperti `DEF-AUTH-002` di tab Defect Log. Catat langkah
   reproduksi, expected, actual, severity, dan bukti screenshot. Hubungkan ID-nya
   ke test case. Jika belum bisa dilanjutkan karena prasyarat gagal, pilih Blocked.

Mulai dengan Register valid, Login valid, lalu Logout. Setelah alur dasar dipahami,
lanjutkan skenario negatif dan batas input pada lembar yang sama. Kirim ID kasus,
langkah, expected, actual, serta pesan error bila perlu bantuan investigasi.

## Akun dan data yang sudah tersedia

- Database aktif sekarang adalah MariaDB XAMPP port 3306. Pada saat perpindahan,
  tabel users/tasks masih kosong. Buat Member melalui Register dan Admin melalui
  `python -m flask --app app create-admin`. Akun pada server MySQL lama tidak ikut
  dipindahkan; file admin-login.txt lama berlaku untuk server lama saja.
- Tiga akun QA dibuat oleh pemeriksaan sebelumnya: dua untuk API/batas input dan
  satu untuk browser. Daftarnya tersimpan pada laporan JSON tersanitasi di
  `artifacts/qa/authentication/`. Tidak ada task yang dibuat/dihapus dalam tahap ini.
- Data QA lama tetap berada di MySQL port 3307. Gunakan email manual yang belum
  terdaftar pada XAMPP agar prasyarat registrasi benar.
- Sesi pengujian asisten sudah ditutup dan server dihentikan. Jalankan launcher
  saat siap, lalu gunakan Chrome/Firefox untuk memulai pengujian manual sendiri.

## Riwayat sebelum pengujian dialihkan

29 pemeriksaan HTTP/MySQL dan 8 skenario browser sudah dijalankan. Satu skenario
browser awalnya gagal karena pesan konfirmasi password tidak terlihat. Perbaikan
CSS sudah diterapkan dan retest skenario tersebut lulus. Rincian ada pada tab
**Hasil Sebelumnya** dan **Defect Log**. Riwayat ini tidak berarti seluruh aplikasi
atau kompatibilitas Chrome/Firefox telah lulus.

Pengujian lanjutan oleh asisten dihentikan setelah pengguna memilih menjalankan
pengujian manual sendiri. Logout melalui browser, browser history setelah logout,
dan pemeriksaan visual Chrome/Firefox masih perlu dilakukan oleh pengguna.

Lembar Excel awal mencantumkan MySQL pada metadata lingkungan. Sebelum retest,
isi lingkungan baru sebagai **MariaDB 10.4.32 / XAMPP / 127.0.0.1:3306**, beserta
browser dan tanggal aktual. Pertahankan hasil lama sebagai riwayat, bukan hasil
pengujian ulang pada engine baru.
