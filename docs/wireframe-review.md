# Review kesesuaian TaskFlow dengan Wireframe dan ERD

Pembaruan implementasi: navbar desktop horizontal, Tugas Terbaru, notifikasi
simpan, dan teks filter kosong sudah diterapkan. Logout kini meminta konfirmasi.
CHECK tersedia pada model dan SQL instalasi baru. Database XAMPP yang sudah ada
memerlukan [migrasi CHECK](../sql/taskflow_add_value_checks.sql) satu kali.
Temuan di bawah mendokumentasikan kondisi sebelum perbaikan.

Tanggal review: 3 November 2026. Implementasi sebagian besar mengikuti field,
alur, dan aturan data baseline, tetapi belum sepenuhnya sesuai. Kekurangan utama
adalah bagian Tugas Terbaru di Dashboard dan notifikasi berhasil tambah/edit.
Navigasi desktop juga berbeda dari keputusan wireframe.

## Sumber dan batas pemeriksaan

- `TaskFlow_Wireframe_v0.2.docx`, diberikan pengguna dari folder Downloads:
  seluruh teks/tabel dan 11 gambar desktop/mobile diperiksa.
- `TaskFlow_Database_Design_ERD_v0.1.docx`, diberikan dari folder yang sama:
  seluruh teks/tabel dan diagram ERD diperiksa.
- Template, controller JavaScript, route, API, validasi, model SQLAlchemy, dan
  [schema SQL](../sql/taskflow_schema.sql) implementasi saat review.
- Metadata database XAMPP aktif diperiksa secara baca-saja: MariaDB 10.4.32.
  Hasil berada di [snapshot struktur](../artifacts/review/database-schema-review.json).

Review ini membandingkan spesifikasi dengan kode dan metadata struktur aktual.
Tidak ada record akun/tugas dibaca, data diubah, atau pengujian fungsi menyeluruh
dijalankan. Status “sesuai pada kode” tetap memerlukan manual testing pengguna.
Screenshot preview terdahulu memakai data contoh dan tidak menggantikan UAT.

## Halaman dan interaksi

| Acuan | Hasil pemeriksaan | Status |
| --- | --- | --- |
| WF-001 Login/Register | Field sesuai; registrasi Member; validasi backend; login gagal generik; login menuju Dashboard | Sesuai pada kode |
| Alur Logout | Tombol tersedia, POST menghapus sesi lalu menuju Login | Sesuai pada kode |
| WF-002 statistik | Total, To Do, In Progress, Done, Terlambat tersedia; scope Member sendiri/Admin seluruh tugas | Sesuai pada kode; susunan visual berubah |
| WF-002 Tugas Terbaru | Ada di gambar Dashboard Member dan Admin, belum ada pada template/query Dashboard | Belum sesuai |
| WF-003 daftar tugas | Tabel desktop/kartu mobile; search judul, filter status/prioritas; Pemilik khusus Admin | Sesuai pada kode |
| WF-004 Tambah/Edit | Form bersama; judul, deskripsi, status, prioritas, deadline, owner khusus Admin; default sesuai | Sesuai pada kode |
| WF-005 detail | Seluruh data tersedia; deskripsi dan metadata menjadi dua panel; aksi Edit/Hapus di atas | Isi sesuai; posisi berubah |
| Keputusan navigasi | Dokumen menetapkan navbar horizontal desktop; aplikasi memakai sidebar. Mobile memakai hamburger/drawer | Desktop berbeda; mobile sejalan |

Detail di daftar dibuka melalui tautan judul, sedangkan sketsa memakai label
“Detail” pada aksi. Form mobile menumpuk status/prioritas pada layar kecil;
sketsa menaruhnya berdampingan. Detail mobile menampilkan deskripsi sebelum
metadata, berbeda dari urutan sketsa. Ini perbedaan penyajian, bukan field hilang.

## State UI

| Acuan | Hasil pemeriksaan | Status |
| --- | --- | --- |
| WF-S01 validasi | Pesan per field; input tetap ada setelah respons validasi gagal | Sesuai pada kode |
| WF-S02 login gagal | “Email atau password tidak sesuai.” tanpa membocorkan akun | Sesuai pada kode |
| WF-S03 belum ada tugas | Pesan berbeda dan tombol Tambah Tugas | Sesuai pada kode |
| WF-S03b filter kosong | Pesan “Tugas tidak ditemukan”; tombol Reset tersedia pada toolbar filter | Fungsi sejalan; teks berbeda dari “Tidak ada tugas yang cocok” |
| WF-S04 konfirmasi hapus | Dialog permanen dengan Batal dan Ya, hapus tugas; fallback konfirmasi browser | Sesuai pada kode |
| WF-S05 loading | Placeholder statistik; tombol memproses/menyimpan ketika request berjalan | Sesuai pada kode |
| WF-S06 simpan gagal | Error tampil; form tidak di-reset saat gagal | Sesuai pada kode |
| WF-S07 sesi habis | Route terlindungi menuju Login; controller task/dashboard menangani 401 | Sesuai pada kode; skenario browser/Back masih perlu diuji manual |
| WF-S08 akses ditolak | 403 fitur Admin; 404 task tidak terlihat oleh Member | Sesuai pada kode |
| WF-S09 simpan berhasil | Data terbaru diarahkan ke detail, tetapi pesan sukses dari API tidak ditampilkan setelah tambah/edit | Belum lengkap |

Notifikasi berhasil hapus sudah ada. Kekurangan WF-S09 berlaku pada tambah/edit:
`tasks.js` langsung menuju `redirect_url`; halaman detail belum menampilkan
notifikasi berhasil. Respons API yang sukses saja belum memenuhi umpan balik UI.

## Database dan business rules

Metadata XAMPP, model, dan SQL sesuai kamus data untuk dua tabel berikut:

- `users`: enam kolom; ID unsigned auto increment; panjang nama/email/hash/role
  sesuai; email UNIQUE; role default `member`; timestamp DATETIME wajib.
- `tasks`: sepuluh kolom; ID dan kedua FK unsigned; panjang judul/status/prioritas
  sesuai; deskripsi TEXT dan deadline DATE nullable; default `to_do`/`medium`;
  dua timestamp DATETIME wajib.
- Kedua FK menunjuk `users.id`, memiliki indeks, dan aturan hapus aktual
  `RESTRICT`. Tidak ada tabel statistik tambahan.
- Kedua tabel InnoDB dengan collation `utf8mb4_unicode_ci`. Backend melakukan
  trim/lowercase email, hashing password, dan validasi panjang/nilai field.
- Pada kode, hanya Admin dapat mengganti owner; creator awal tidak berubah.
  Member dibatasi `owner_id` dari sesi, termasuk untuk statistik.
- Timestamp UTC diisi SQLAlchemy; tampilan dikonversi ke WIB. Overdue dihitung
  terhadap tanggal Jakarta, tidak memasukkan Done atau deadline hari ini.

**Catatan constraint:** bagian 1 ERD menyebut pembatasan nilai melalui backend
dan constraint database jika didukung. Saat ini role/status/prioritas dibatasi
oleh validator aplikasi; model, SQL, dan database aktual belum memiliki CHECK
constraint. Jadi penguatan di lapisan database ini belum diterapkan. UNIQUE,
NOT NULL, default, dan FK sudah tersedia. Penambahan CHECK perlu ditinjau dan
disetujui sebelum mengubah schema/data yang sudah ada.

Pemakaian MariaDB bawaan XAMPP menggantikan MySQL standalone merupakan keputusan
lingkungan yang sudah disetujui pengguna. Perubahan tersebut tidak menambah
tabel atau mengubah kolom ERD.

## Arahan visual dan tindak lanjut

Wireframe menyatakan low-fidelity dan memperbolehkan detail visual final
disesuaikan tanpa mengubah kebutuhan PRD. Warna biru utama, panel lebih berwarna,
dan transisi halus mengikuti arahan personal pengguna; perbedaan warna tidak
menjadi defect kesesuaian. Diagram komposisi status juga memakai data yang sudah
ada, tetapi tidak menggantikan komponen Tugas Terbaru yang ada pada sketsa.

1. Lengkapi Tugas Terbaru sesuai scope role. Jumlah item, urutan, dan makna kotak
   pada sketsa belum didefinisikan jelas; jangan menganggapnya fitur checklist baru.
2. Lengkapi notifikasi berhasil tambah/edit pada UI.
3. Sepakati sidebar sebagai revisi navigasi atau kembalikan navbar horizontal;
   permintaan tampilan modern belum merupakan persetujuan khusus mengganti
   keputusan navigasi baseline.
4. Selaraskan teks filter tanpa hasil; tinjau kebutuhan CHECK constraint.
5. Jalankan manual testing setelah perbaikan yang disepakati selesai.

Review ini hanya memperbarui catatan kesesuaian. Fitur, schema, dan dokumen
baseline asli tidak diubah.
