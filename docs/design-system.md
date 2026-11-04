# TaskFlow — Personal UI Direction

Catatan ini mendokumentasikan iterasi visual awal. Palet yang dipakai aplikasi
saat ini tercantum di [README](../README.md#tampilan-aplikasi) dan
[`app.css`](../static/css/app.css).

Arahan visual pengguna pada 2 November 2026: modern di seluruh alur, signature
biru, referensi task management seperti Trello/Jira, dan transisi yang halus.
Arahan ini menjadi acuan visual pada tahap awal. Functional requirements,
kontrak API, aturan akses, dan struktur database tetap dipertahankan.

Pembaruan 3 November 2026: pengguna meminta palet lebih berwarna karena tampilan
terlalu dominan putih. Sidebar kini biru gelap; permukaan utama memakai biru muda,
lavender, mint, dan peach. Biru cobalt tetap menjadi highlight utama.

Pembaruan kedalaman visual memakai header Dashboard biru tua dengan ilustrasi
kartu bertumpuk, kartu statistik terpisah, dan bayangan pada panel interaktif.
Aksen lavender, biru, mint, dan peach membedakan status dan keterlambatan.
Ilustrasi Login dan Register memakai perspektif CSS. Efek angkat pada kartu
statistik mengikuti preferensi pengurangan gerak.

## Palet

| Token | Warna | Penggunaan |
| --- | --- | --- |
| Cobalt | `#2563EB` | Aksi utama, identitas, fokus navigasi |
| Deep blue | `#1D4ED8` | Hover/pressed aksi utama |
| Sidebar blue | `#18386F` | Sidebar dan pemisah area navigasi |
| Pale blue | `#E0EAFF` | Deskripsi tugas, form, dan In Progress |
| Lavender | `#EEE3FF` | Informasi tugas, filter, dan To Do |
| Mint | `#DDF3E8` | Done dan empty state |
| Peach | `#FFECD7` | Panel deadline/overdue |
| Rose | `#FCE3E9` | Aksi hapus dan prioritas High |
| Navy | `#172B4D` | Teks utama |
| Slate | `#52627B` | Teks pendukung di atas permukaan berwarna |
| Mist | `#EDF0FA` | Latar aplikasi |
| Paper | `#FCFDFF` | Input agar berbeda dari panel berwarna |

Hijau untuk Done, merah untuk keterlambatan/aksi berbahaya, dan amber untuk
prioritas Medium. Label teks dipertahankan sehingga makna tidak bergantung warna saja.
Palet dan radius disimpan sebagai CSS variables pada `static/css/app.css`.

## Komponen

- Login/Register: panel brand biru dan form yang lega; di mobile form menjadi fokus.
- Logo sederhana dan ikon SVG dibuat untuk TaskFlow, tanpa menyalin logo Atlassian.
- Sidebar: Dashboard, Tugas Saya/Kelola Tugas, Tambah Tugas, identitas akun, Logout.
- Navigasi aktif ditandai secara visual dan `aria-current`; keyboard memiliki focus ring.
- Daftar tugas memakai tabel desktop dan kartu mobile otomatis pada layar ≤767px.
- Form dibagi menjadi informasi tugas dan pengaturan status/prioritas/deadline.
- Detail tugas memisahkan deskripsi dan metadata.
- Warna baris/kartu tugas mengikuti status; status tetap ditulis sebagai teks.
- Detail memakai biru muda untuk deskripsi dan lavender untuk metadata. Panel
  menggunakan warna rata dan aksen border, bukan ornamen tambahan.
- Konfirmasi hapus memakai dialog aplikasi; Batal mendapat fokus awal dan Escape
  dapat membatalkan dialog. Browser tanpa dukungan dialog memakai konfirmasi native.
- Lihat/Sembunyikan password tersedia tanpa mengubah nilai password.
- Dashboard memakai satu strip angka, diagram proporsi status, dan panel overdue.
  Kartu/label status menuju filter nyata. Angka diambil dari API, dengan placeholder,
  empty state, retry, dan keterangan jika data terakhir gagal diperbarui.

Ilustrasi kolom pada panel Login bersifat dekoratif (`aria-hidden`); ini bukan
penambahan fitur Kanban atau drag-and-drop pada MVP.

## Motion

| Interaksi | Perilaku |
| --- | --- |
| Navigasi antardokumen | Konten baru memudar masuk selama 170 ms tanpa snapshot atau perubahan skala |
| Kartu dan tombol | Kartu terangkat saat hover. Tombol sedikit mengecil saat ditekan |
| Palet warna dan checklist | Centang warna muncul dengan animasi pendek. Checkbox memberi respons singkat saat dicentang |
| Sidebar mobile | Slide sekitar 220ms; Escape menutup dan mengembalikan fokus |
| Dialog | Fade dan slide 8px, sekitar 180ms |
| Pesan status | Fade dan slide 4px, sekitar 170ms |
| Statistik Dashboard | Angka dan segmen bar bergerak bersama selama sekitar 580 ms. Saat diperbarui, animasi dimulai dari nilai yang terlihat |

Animasi dekoratif berulang tidak digunakan. Spinner hanya muncul ketika request
Login/Register atau pembaruan statistik diproses. `prefers-reduced-motion: reduce` menonaktifkan animasi dan
transisi non-esensial. Navigasi tidak ditunda oleh timer JavaScript.

## Pemeriksaan

74 pengujian Python dan 14 pengujian JavaScript lulus; sintaks JavaScript dan
dependency diperiksa. Tiga pengujian di antaranya memastikan preview memakai data
contoh, tidak memanggil database, dan tidak membuka API mutasi aplikasi asli.

Browser bawaan aplikasi dipakai untuk pemeriksaan visual pada 1280×720/1280×800
dan 390×844. Login, Register, daftar tugas, form Admin, dialog hapus, serta drawer
mobile diperiksa. Lihat password, Batal dialog, dan Escape drawer dicoba langsung.
Screenshots berada pada `artifacts/ui/`.

Review palet 3 November 2026 memakai preview baca-saja dengan data contoh.
Detail, Dashboard, daftar tugas, form, serta Login ditinjau pada desktop. Login
dan daftar kartu mobile ditinjau pada 390×844 tanpa overflow horizontal;
drawer mobile tetap dapat dibuka dan ditutup dengan Escape. Sampel teks utama
dan pendukung Dashboard/sidebar diperiksa dengan rasio kontras minimal 4,5:1.
Pemeriksaan ini terbatas pada UI preview, bukan pengujian ulang fitur/database.

Screenshot terbaru memakai nama `*-color-*.jpg`; detail desktop memakai
`task-detail-color-desktop.jpg`. Transisi/reduced-motion yang sudah ada tetap digunakan.

## Status kesesuaian wireframe

Pada 3 November 2026 pengguna memberikan dokumen Wireframe v0.2 dan ERD v0.1.
Teks serta seluruh gambar diperiksa dan dibandingkan dengan kode. Mayoritas
field dan aturan sesuai, tetapi Dashboard belum memiliki Tugas Terbaru dan UI
belum menampilkan notifikasi berhasil tambah/edit. Navbar horizontal pada
baseline juga berbeda dari sidebar implementasi; perubahan navigasi ini belum
disepakati secara khusus sebagai revisi baseline.

Lihat [hasil perbandingan lengkap](wireframe-review.md), termasuk metadata
database aktual dan catatan CHECK constraint. Warna serta transisi mengikuti
arahan personal pengguna dan keleluasaan detail visual pada wireframe low-fidelity.

Dashboard juga diperiksa pada 1280×800 dan 390×844 tanpa overflow horizontal.
Perbarui, navigasi status ke daftar terfilter, tampilan Admin, serta empty state
dicoba memakai sample data. Skenario retry/stale/401 diuji di controller JavaScript.

Temuan review yang diperbaiki:

- Login semula memiliki scroll vertikal yang tidak perlu pada 1280×720; spacing
  untuk layar pendek disesuaikan dan halaman kini muat setinggi viewport.
- Tabel memiliki scrollbar vertikal kecil akibat pembulatan tinggi; overflow
  vertikal dibersihkan. Mobile memakai kartu agar aksi tetap terlihat.

Pengujian browser di atas memakai server preview dan data contoh, bukan MySQL.
Persistensi/CRUD nyata, alur login/logout terpadu, pengukuran reduced-motion di
perangkat pengguna, serta kompatibilitas Chrome dan Firefox masih perlu diuji.

## Preview lokal

```powershell
python -m tools.preview_ui
```

Buka http://127.0.0.1:5051/login atau http://127.0.0.1:5051/tasks.
Dashboard: `/dashboard`, `/preview/admin-dashboard`, `/preview/empty-dashboard`.
Endpoint statistik pada server preview hanya menghitung objek contoh dalam memori.
Server ini terpisah dari aplikasi asli, terikat ke loopback, dan tidak mendaftarkan
API mutasi. Form/Logout pada preview tidak menjalankan perubahan nyata.
Identitas contoh ditampilkan untuk meninjau UI, bukan akses akun sungguhan.
Hentikan dengan Ctrl+C. Aplikasi asli tetap memakai `python -m flask --app app run`.

## Referensi

Pola navigasi mengambil inspirasi dari [panduan navigasi Jira](https://www.atlassian.com/software/jira/guides/navigation/overview)
dan pengelompokan informasi tugas dari [Trello](https://trello.com/tour), dengan
identitas visual TaskFlow sendiri.

Implementasi gerak mengacu pada [View Transitions](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@view-transition)
dan [prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion).
