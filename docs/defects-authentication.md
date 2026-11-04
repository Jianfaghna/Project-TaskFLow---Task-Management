# Defect Authentication

## DEF-AUTH-001 — Pesan konfirmasi password tidak terlihat

- Severity: Medium. Status: Closed setelah retest browser.
- Acuan: AC-AUTH-003. Kasus: AUTH-UI-002.
- Lingkungan: aplikasi Flask asli, MySQL 8.4.13, browser bawaan aplikasi.
- Langkah: buka Register, isi field valid tetapi konfirmasi password berbeda,
  lalu kirim form.
- Expected: registrasi ditolak dengan pesan spesifik yang terlihat di bawah field
  konfirmasi dan fokus pada field tersebut.
- Actual awal: API 422 dan pesan umum muncul; teks error konfirmasi tersedia pada
  DOM tetapi CSS `display:none` sehingga pengguna tidak dapat membacanya.
- Penyebab: password input berada dalam `.password-field`, sedangkan feedback
  berada di luar wrapper. Selector sibling Bootstrap tidak menjangkau feedback.
- Perbaikan: `.invalid-feedback:not(:empty) { display: block; }` pada app.css.
  Pesan yang dikosongkan oleh JavaScript tidak ditampilkan.
- Retest: skenario yang sama menampilkan pesan dengan `display:block`; fokus tetap
  tepat. Konfirmasi diperbaiki, Register berhasil dan berpindah ke Login.

Sebelum perbaikan:

![Sebelum perbaikan](../artifacts/qa/authentication/defect-auth-001-before.jpg)

Setelah perbaikan dan retest:

![Setelah perbaikan](../artifacts/qa/authentication/defect-auth-001-retest.jpg)

Pengguna akan melanjutkan pengujian manual. Temuan berikutnya dapat memakai ID
DEF-AUTH-002 tanpa mengubah riwayat hasil asisten.
