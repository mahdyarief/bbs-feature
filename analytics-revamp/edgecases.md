# Edge Cases — Analytics Revamp

> **Status: PENDING** — jawab langsung di file ini, pilih opsi atau tulis custom. Setelah semua di-decide, update `spec.md` bila ada perubahan behavior.
> Angka prod di bawah diverifikasi 2026-12-14 (AY aktif id 27, 2026/2027).

## EC-01: Secondary/JC/Kindergarten tidak punya dashboard
**Scenario:** 12 dari 25 dashboard membaca precompute `aisb_grade_cat*` yang **hanya berisi Primary** (1.504 siswa, 7 campus). Cohort prod 1.773 siswa; **88 siswa** (Secondary 34, Kindergarten 46, JC 8) tidak punya data di precompute sehingga dashboard mereka kosong. Siswa P1–P6 di satu campus yang tidak masuk ETL juga bisa kosong (separuh lebih siswa TK belum punya nilai).

| Opsi | Behavior |
|---|---|
| (A) v1 tampilkan empty-state informatif ("Dashboard jenjang ini belum tersedia") + KPI operasional | Jujur, cepat, tidak butuh ETL. |
| (B) Tambah jenjang ke precompute `aisb_*` di v1 | Dashboard terisi, tapi butuh kerja ETL + validasi skema `grade` Secondary yang beda. |
| (C) Sembunyikan menu dashboard untuk level yang tak ter-cover | User tidak lagi menekan menu kosong, tapi kehilangan akses KPI. |

**Decision:** _TBD_

---

## EC-02: Dashboard menampilkan data historis berlapis (satu siswa per tahun)
**Scenario:** `view_lo_analytics` join `class_year cy ON cy.id = sr.class_year_id` → siswa muncul sekali per tahun historis (2026/27: 541, 2025/26: 501, 2024/25: 477). Precompute `aisb_*` juga menyimpan satu set per tahun (`_14`…`_27`), jadi drill-down tanpa filter AY bisa mencampur tahun.

| Opsi | Behavior |
|---|---|
| (A) Paksa filter AY aktif di setiap dashboard | Angka bersih, butuh update semua 60 kartu. |
| (B) Tambah filter AY di KPI strip dan biarkan dashboard menampilkan multi-tahun | User bisa pilih tahun; risiko salah baca tetap ada bila default "semua". |
| (C) Ubah view agar aditif: kolom `academic_year` eksplisit dan dashboard wajib filter | Paling benar, tapi menyentuh DDL view (di luar "document only"). |

**Decision:** _TBD_

---

## EC-03: Definition of "coverage" — pilih numerator
**Scenario:** Kedua metrik coverage berbeda arti: (i) **cakupan dashboard** = level punya precompute `aisb_*` (Primary ya; Secondary/TK/JC tidak), (ii) **cakupan nilai** = cohort punya `grade` (1.044/1.773 = 58,9%), (iii) **cakupan LIG** = 543/1.773.

| Opsi | Behavior |
|---|---|
| (A) Tampilkan dua kartu terpisah: "cakupan dashboard" (per jenjang) dan "cakupan nilai" (per cohort) | Paling informatif; menjawab P-A dan P-D sekaligus. |
| (B) Satu angka gabungan "cakupan analitik" | Sederhana, tapi menyesatkan (dua masalah berbeda). |
| (C) Hanya tampilkan "cakupan nilai" | Menyorot input guru, mengabaikan masalah jenjang. |

**Decision:** _TBD_

---

## EC-04: Guru belum input sama sekali (41% cohort)
**Scenario:** 729 dari 1.773 siswa cohort 2026/2027 belum punya `grade`; TK (46) belum punya penilaian apa pun. KPI bisa tampil `0`.

| Opsi | Behavior |
|---|---|
| (A) Tampilkan `0` dengan tooltip "belum ada input" | Jujur; user paham bukan bug. |
| (B) Tampilkan "—" saat benar-benar nol untuk cohort | Membedakan "nol" dari "belum ada". |
| (C) Tampilkan `0` tanpa penjelasan | Risiko dikira bug (keluhan lama terulang). |

**Decision:** _TBD_

---

## EC-05: KPI `students_graded_today = 0` di hari libur
**Scenario:** Nilai prod K1 = 0 hari ini (akhir pekan/libur). User bisa menyimpulkan fitur mati.

| Opsi | Behavior |
|---|---|
| (A) Tampilkan `0` + label hari/tanggal agar jelas libur | Kontekstual. |
| (B) Ganti KPI jadi "nilai 7 hari" sebagai metrik utama, K1 jadi sekunder | Lebih tahan libur. |
| (C) Tambahkan kalender hari-efektif; sembunyikan K1 saat libur | Kompleks, butuh data kalender akademik. |

**Decision:** _TBD_

---

## EC-06: Token embed kedaluwarsa saat tab lama dibiarkan
**Scenario:** TTL 5 menit; tab dibuka berjam-jam. Iframe di-reload otomatis bisa 401 bila token sudah lewat.

| Opsi | Behavior |
|---|---|
| (A) Minta token baru tiap Refresh & tiap auto-refresh 60 detik | Aman, request lebih sering (kecil). |
| (B) TTL 30 menit, minta hanya saat Refresh manual | Lebih hemat, celah keamanan lebih lebar. |
| (C) Token 5 menit + minta baru hanya bila iframe error 401 | Reaktif, recovery lebih lambat. |

**Decision:** _TBD_

---

## EC-07: Multi-campus user
**Scenario:** Sebagian user punya akses >1 campus. Parameter `campus` di Metabase harus di-scope.

| Opsi | Behavior |
|---|---|
| (A) Dropdown campus di UI; token menyertakan campus terpilih (divalidasi sesi) | Fleksibel, aman. |
| (B) Selalu "semua campus milik user" dalam satu array | Satu tampilan agregat. |
| (C) Paksa satu campus default; tanpa pemilih | Sederhana, kurang fleksibel. |

**Decision:** _TBD_

---

## EC-08: Endpoint KPI lambat saat jam sibuk
**Scenario:** `grade` 1,56 juta baris; p50 sum 1.061–1.141 ms sekarang, tapi jam sibuk bisa naik.

| Opsi | Behavior |
|---|---|
| (A) Timeout 3 detik; fallback "data tidak tersedia" | Sesuai NFR-01. |
| (B) Cache 30 detik di backend (Redis/in-memory) | Lebih ringan, tapi melanggar "≤5 menit" hanya sedikit (masih aman). |
| (C) Precompute KPI tiap 60 detik via cron | Paling ringan saat dibaca, ada lag maks 60 detik. |

**Decision:** _TBD_

---

## EC-09: Auto-refresh vs iframe reload
**Scenario:** Auto-refresh 60 detik me-reload iframe juga bisa mengganggu user yang sedang scroll/klik filter di dashboard.

| Opsi | Behavior |
|---|---|
| (A) Auto-refresh hanya KPI strip; iframe hanya saat Refresh manual | Tidak mengganggu interaksi. |
| (B) Auto-refresh keduanya tiap 60 detik | Data paling segar, UX terganggu. |
| (C) Auto-refresh iframe hanya saat tab visible dan tidak ada interaksi 2 menit terakhir | Kompleks, paling halus. |

**Decision:** _TBD_

---

## EC-10: Item soft-deleted masih dipilih/bookmark
**Scenario:** 17 code lama (type 1) sudah soft-deleted tapi mungkin ada di URL/bookmark user.

| Opsi | Behavior |
|---|---|
| (A) `/embed-token` menolak dengan 404 + UI "item tidak tersedia" | Bersih. |
| (B) Redirect otomatis ke code pengganti (mis. `1`→`33`) via peta migrasi | UX mulus, butuh peta lengkap. |
| (C) Tampilkan apa adanya bila dashboard Metabase masih ada | Risiko data tak konsisten. |

**Decision:** _TBD_

---

## EC-11: Secret rotation
**Scenario:** Embedding secret bocor di bundle publik saat ini. Setelah migrasi ke server-signing, secret lama harus dianggap compromised.

| Opsi | Behavior |
|---|---|
| (A) Rotate secret Metabase segera setelah FE v2 deploy | Paling aman; deploy lama langsung mati. |
| (B) Rotate setelah ada konfirmasi tidak ada client lama di produksi | Ada jendela risiko. |
| (C) Biarkan; anggap internal | Tidak bisa diterima — secret publik = siapa pun bisa sign JWT. |

**Decision:** _TBD_

---

## EC-12: Level tanpa penilaian (TK/Nursery)
**Scenario:** 46 siswa TK/Pre-Nursery/Nursery tanpa LIG maupun grade, dan juga tanpa precompute. Dashboard LO relevan atau tidak?

| Opsi | Behavior |
|---|---|
| (A) Kecualikan TK dari coverage cohort | Coverage lebih jujur untuk level yang memang dinilai. |
| (B) Sertakan; angka `0` menunjukkan belum ada input | Konsisten tapi menurunkan coverage. |
| (C) Tampilkan coverage terpisah per jenjang (TK vs Primary vs Secondary) | Paling informatif. |

**Decision:** _TBD_

---

## EC-13: Dua database — prod vs warehouse
**Scenario:** KPI dibaca dari DB prod (id 3), tetapi `coverage.in_dashboard` dan sebagian dashboard dibaca dari warehouse BBS Analytics (id 2). Backend NestJS saat ini punya satu koneksi TypeORM.

| Opsi | Behavior |
|---|---|
| (A) Backend pakai dua DataSource (prod + warehouse read-only) | Akurat & realtime; butuh konfigurasi koneksi kedua. |
| (B) Coverage dashboard dihitung via Metabase API / job harian, disimpan di tabel cache prod | Satu koneksi, tapi ada lag (≤1 hari). |
| (C) v1 satu koneksi: **hanya** KPI prod + empty-state jenjang; coverage dashboard ditunda | Paling cepat rilis; coverage card per jenjang jadi parsial. |

**Decision:** _TBD_

---

## EC-14: Kartu berbasis `report` final tertinggal dari `grade`
**Scenario:** Dashboard 27 (awardees), 29, 33, 36 memakai `view_*` yang membaca `report`; lag median `grade`→`report` = 21,9 hari (p95 75,4). Dashboard ini akan terus "basi" meski Freshness badge menunjukkan "Diperbarui 2 menit lalu" (karena halaman baru dirender, bukan datanya baru).

| Opsi | Behavior |
|---|---|
| (A) Labeli dashboard berbasis `report` sebagai "official snapshot" + tampilkan tanggal snapshot, terpisah dari KPI live | Jujur, user paham bedanya. |
| (B) Ubah view awardee/leaps ke `grade` live di v1 | Menghapus lag, tapi perlu definisi bisnis awardee. |
| (C) Tidak diubah; andalkan freshness badge | Menyesatkan — badge hanya soal refresh halaman. |

**Decision:** _TBD_

---

## EC-15: Token OAuth Metabase MCP untuk pengembangan
**Scenario:** Inventory kartu butuh OAuth 2.1 PKCE + audience `resource`. Token berisi `refresh_token` dan tidak boleh bocor.

| Opsi | Behavior |
|---|---|
| (A) Token hanya di `features/analytics-revamp/_mcp_token.json`, di-gitignore | Aman untuk dev lokal. |
| (B) Simpan di env/secret manager organisasi | Lebih aman untuk tim. |
| (C) Commit token | **Dilarang** — setara membocorkan akses Metabase. |

**Decision:** _TBD_
