# Dashboard & Statistics

Modul ini mengikuti FR-DASH-001–004, AC-DASH-001–003, BR-019, dan BR-020 dari
baseline PRD. Tidak ada tabel, kolom, status, atau aturan akses baru.

## Alur dan file

1. `pages.py` melayani halaman `/dashboard` setelah pemeriksaan login.
2. `templates/dashboard.html` menyusun ringkasan. Nilai awal “—” berarti belum dimuat.
3. `static/js/dashboard.js` mengambil `GET /api/dashboard/stats` saat dibuka,
   tombol Perbarui ditekan, atau halaman dipulihkan melalui browser history cache.
4. `taskflow/dashboard.py` menghitung seluruh angka dalam satu query SQL agregasi.
   `COUNT(CASE WHEN … THEN 1 END)` menghasilkan nol untuk kelompok kosong.
5. `scope_tasks()` di `taskflow/tasks/queries.py` menerapkan scope yang sama pada daftar/detail/statistik:
   Member hanya `owner_id` miliknya; Admin seluruh tugas termasuk miliknya sendiri.
6. `static/css/app.css` mengatur susunan desktop/mobile, hover/focus, dan transisi.

Backend menentukan scope dari sesi, bukan parameter URL. Tidak ada cache statistik
tersimpan atau tabel tambahan. Setiap request sukses membaca ulang kondisi database.

## Kontrak API

`GET /api/dashboard/stats`, wajib login, HTTP 200:

```json
{
  "success": true,
  "message": "Statistik tugas.",
  "data": {
    "total": 4,
    "to_do": 2,
    "in_progress": 1,
    "done": 1,
    "overdue": 1,
    "scope": "own",
    "as_of": "2026-11-02",
    "updated_at": "2026-11-02T12:00:00Z"
  }
}
```

Contoh di atas hanya ilustrasi. `scope` bernilai `own` atau `all`. `as_of` adalah
tanggal Jakarta untuk perhitungan deadline; `updated_at` waktu pengambilan dalam UTC
yang ditampilkan sebagai WIB. Sesi tidak valid mendapat 401. Kegagalan database
mendapat 500 tersanitasi, tanpa mengubah angka menjadi nol. Respons memakai no-store.

Overdue = `due_date < tanggal hari ini di Asia/Jakarta AND status != done`.
Deadline hari ini, tanpa deadline, dan Done tidak termasuk. Overdue merupakan bagian
dari To Do/In Progress, sehingga tidak boleh dijumlahkan lagi sebagai status keempat.
Persentase selesai = Done / Total × 100; persentase tampilan dibulatkan ke bilangan
bulat (jumlah persentase yang ditampilkan dapat berbeda satu poin karena pembulatan).

## Interaksi dan kondisi layar

- Kartu Total menuju daftar tugas; kartu/baris status menuju filter status terkait.
- Panel overdue menuju daftar lengkap dengan deadline/penanda terlambat. Tidak
  menambahkan filter overdue yang belum termasuk rancangan Search & Filter.
- Perbarui menonaktifkan tombol sementara, mempertahankan posisi/fokus, dan
  mengumumkan hasil melalui status. Request ganda dicegah.
- Gagal pertama kali: angka tetap “—”, pesan error, tombol retry tersedia.
- Gagal setelah sukses: angka terakhir tetap terlihat dengan penanda pembaruan gagal.
- Data kosong: angka nol dan ajakan menambah tugas; diagram disembunyikan.
- Grafik memakai segmen dengan label teks/persentase, bukan warna saja.
- Transisi lebar 320ms dan hover singkat menghormati prefers-reduced-motion.

## Test cases dan hasil

| ID | Skenario / hasil yang diharapkan | Pemeriksaan |
| --- | --- | --- |
| TC-DASH-001 | Member hanya menghitung task miliknya | Lulus query fixture + HTTP |
| TC-DASH-002 | Admin menghitung semua pemilik termasuk dirinya | Lulus query fixture + HTTP |
| TC-DASH-003 | Empty scope menghasilkan semua angka nol | Lulus query fixture + UI controller |
| TC-DASH-004 | Done/today/null deadline tidak dihitung overdue | Lulus query fixture |
| TC-DASH-005 | Pergantian hari WIB menyesuaikan overdue | Lulus clock boundary |
| TC-DASH-006 | Create/update/Done/reopen/reassign/delete tercermin pada request berikutnya | Lulus query fixture |
| TC-DASH-007 | Manipulasi parameter scope/role/owner tidak membuka tugas lain | Lulus HTTP |
| TC-DASH-008 | Sesi kosong/kedaluwarsa ditolak; UI mengarahkan login | Lulus HTTP + controller |
| TC-DASH-009 | Gagal database tidak membocorkan query/credential atau angka nol | Lulus HTTP |
| TC-DASH-010 | Retry, stale data, response tidak lengkap, dan request ganda | Lulus controller |
| TC-DASH-011 | Kembali melalui history mengambil ulang statistik | Lulus controller |
| TC-DASH-012 | Perbarui, link status, mobile, Admin, dan empty state | Lulus browser preview |

10 test Python baru menjalankan SQL agregasi nyata melalui fixture SQLite sementara
(hanya tabel minimal pengujian), sekaligus kompilasi dialek MySQL. 7 test JavaScript
baru memeriksa perilaku asynchronous. Seluruh suite: 74 Python + 14 JavaScript lulus.
Ini tidak menggantikan integrasi MySQL atau alur login/CRUD nyata di browser.

Defect produk terbuka: tidak ditemukan dalam cakupan pemeriksaan di atas.

## Praktik di laptop

Preview tampilan dengan data contoh, tanpa MySQL:

```powershell
python -m tools.preview_ui
```

Buka `/dashboard`, `/preview/admin-dashboard`, dan `/preview/empty-dashboard` pada
http://127.0.0.1:5051. Coba Perbarui dan klik setiap status. Hasilnya harus sesuai
daftar terfilter. Preview tidak menyimpan perubahan; hentikan server dengan Ctrl+C.

Setelah MySQL tersedia: buat dua Member dan satu Admin. Catat Total/status/overdue,
lalu create, edit status, pindah pemilik, dan hapus tugas melalui aplikasi nyata.
Setiap kembali ke dashboard/Perbarui, cocokkan perubahan angka dengan isi database.
Uji juga melalui Postman dengan cookie session dari login. Simpan hasil aktual dan
defect pada lembar pengujian. Kompatibilitas Chrome/Firefox masih perlu diperiksa.

Referensi implementasi: [SQLAlchemy CASE](https://docs.sqlalchemy.org/en/20/core/sqlelement.html#sqlalchemy.sql.expression.case)
dan [status aria-busy](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-busy).
