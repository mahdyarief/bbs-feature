---
feature: Analytics Revamp (Smartbag Analysis)
slug: analytics-revamp
status: draft
author: OpenClaude (deep analysis: api_nest analytic module, bbs client analytics views, Metabase v0.65.2.1, prod DB)
date: 2026-12-14
target_release: TBD
owners: [ihsan]
---

# Analytics Revamp (Smartbag Analysis) — PRD + Implementation Brief

## 1. Ringkasan Eksekutif

Fitur analysis Smartbag saat ini dibangun sebagai **iframe embedding ke Metabase** (`analytics.binabangsaschool.dev`, Metabase v0.65.2.1). Tiga portal admin (`ABAnalytic`, `PrincipalAnalytic`, `HoDAnalytic`) hanya melakukan satu hal: menandatangani JWT pendek di browser, lalu memuat `{analyticBaseUrl}/embed/dashboard/{code}?params...#bordered=true&titled=true` di dalam `<iframe>`.

Keluhan user (Ms Lina) punya empat akar masalah, diverifikasi lewat akses live ke Metabase (OAuth MCP) dan DB (2026-12-14):

1. **P-A — Dashboard tidak mencakup seluruh jenjang (akar utama "several items fail to display data").** 12 dari 25 dashboard membaca tabel precompute `aisb_grade_cat*` di database warehouse **BBS Analytics**, dan tabel itu **hanya berisi Primary** (1.504 siswa dari 7 programme × P1–P6). Cohort aktif di BBS Prod adalah 1.773 siswa, sehingga **269 siswa Secondary (34), Kindergarten/Pre-Nursery (46), dan Junior College (8) tidak muncul di dashboard utama**. Sub-issue: P1 punya 305 siswa di prod tapi hanya sebagian muncul di precompute.
2. **P-B — Dashboard berbasis `view_*` memotong siswa lewat join.** 10 dashboard lain membaca `view_po_*` di BBS Prod. Contoh `view_lo_analytics` menampilkan hanya **541 dari 1.773 siswa (30,5%)** karena `FROM student_report sr JOIN ... lig` + filter `mark IS NOT NULL` (hanya 542 siswa punya LIG; P3–P6 memakai `grade`, bukan LIG). Catatan: view ini **tidak** dipakai kartu mana pun, jadi ini mencerminkan pola join yang sama, bukan bukti kerusakan langsung.
3. **P-C — Tidak ada refresh, freshness, atau recovery di UI.** Iframe tidak punya polling, tidak ada label "Diperbarui X lalu", `height={1200}` hardcoded memotong dashboard panjang, dan error state hanya teks. Tab yang dibiarkan terbuka berhari-hari menampilkan data basi tanpa user sadar.
4. **P-D — Kelengkapan input guru rendah.** Dari 1.773 siswa cohort 2026/2027, **729 siswa (41,1%) belum punya satu pun `grade`** dan hanya 543 yang punya LIG. Sebagian "data tidak muncul" adalah karena guru belum menginput, bukan bug — tetapi UI tidak pernah membedakan keduanya.

Koreksi penting terhadap asumsi awal (diperbaiki setelah akses Metabase live):
- **Data prod dan replika warehouse identik** di level `grade` (`count=1.566.065`, `max(updated_at)` sama persis). Staleness **bukan** akibat sinkronisasi ETL.
- **Dashboard tidak menunggu finalisasi laporan.** `student_report` tidak punya kolom `status`; hanya `view_ebadge_summary` yang punya `report_status`, dan itu tidak dipakai sebagai filter. Hanya **4 dari 27 view** menyentuh tabel `report`.
- **`view_lo_analytics` yang jadi dasar analisis awal ternyata tidak dipakai kartu mana pun.** Dashboard mayoritas justru membaca precompute `aisb_*`. Akar keluhan yang benar adalah cakupan jenjang + UX tanpa freshness.

## 2. Latar Belakang & Bukti

### 2.1 Bagaimana fitur bekerja sekarang

`smartbag/bbs/client/src/views/analytics/principalAnalytic/PrincipalAnalytic.jsx:42-75`:

- Ambil daftar `analytics` dari API (`analyticType: "PRINCIPAL"`).
- `new jose.SignJWT({ resource: { dashboard: Number(analyticCode) }, params: { campus: [...] } })`, di-sign **di browser** dengan `analyticSecretKey` yang di-inject sebagai `VITE_APP_ANALYTIC_SECRET_KEY` (`client/src/config/api/client.config.js:9`).
- `iframeUrl = analyticBaseUrl + "/embed/dashboard/" + token + "#bordered=true&titled=true"`.
- `<iframe height={1200} loading="lazy" onLoad={() => setIsLoading(false)} onError={...} />`.

Pola identik di `abAnalytic/ABAnalytic.jsx:39-53` dan `hodAnalytic/HoDAnalytic.jsx:49-66`.

### 2.2 Sumber data kartu (hasil Metabase MCP, 2026-12-14)

Kartu dashboard **tidak** membaca satu DB. Terdapat dua database Postgres terdaftar di Metabase:

| DB | id | Isi | Dipakai oleh |
|---|---|---|---|
| **BBS Analytics** (`db_analytic`) | 2 | Replika prod (392 tabel) **+ tabel precompute** `aisb_grade_cat*`, `aisb_grade_cat_level*`, `aisb_grade_cat_class*` (satu set per tahun: `_14`…`_27`) | 12 dari 25 dashboard (dashboard utama) |
| **BBS Prod** (`binabangsa_prod_mig_v01`) | 3 | DB aplikasi live; di sini semua `view_*` (27 view) berada | 10 dari 25 dashboard (LO, ebadge, award, monitor) |

**Replika identik di level `grade`**: `count(*)` = 1.566.065 dan `max(updated_at)` = 2026-12-11T03:38:35 di **kedua** DB. Jadi staleness dashboard **bukan** berasal dari sinkronisasi ETL, melainkan dari (a) tabel precompute `aisb_*` yang hanya berisi Primary, dan (b) `view_*` yang kehilangan siswa lewat join.

**Komposisi sumber per dashboard** (resolusi `{{#card}}` rekursif terhadap 25 dashboard / 45 kartu unik):

| Sumber | Jumlah dashboard | ID dashboard |
|---|---|---|
| Precompute `aisb_*` (warehouse) | 12 | 2, 3, 5, 7, 18, 19, 21, 22, 23, 41, 42 (+ model terkait) |
| `view_*` (BBS Prod) | 10 | 9, 10, 13, 20, 26, 27, 28, 29, 33, 36, 37, 40, 43 |
| Hanya `view_lo_grade` | 1 | 9 |
| Hanya `view_p3_6_mark` | 1 | 10 |

**Temuan penting**: `view_lo_analytics` — view yang dipakai sebagai bukti awal "541 dari 1.773 siswa" — **tidak direferensikan oleh satu kartu dashboard pun**. Analisis 30,5% itu valid sebagai gambaran keterbatasan view itu, tetapi **bukan** penyebab langsung keluhan user. Yang benar-benar tampil ke user adalah dashboard `aisb_*` (Primary, 1.504 siswa) dan `view_*` di atas.

**Cakupan precompute `aisb_grade_cat_27`**: 1.504 siswa, **hanya Primary**, tersebar di 7 campus (PIK 551, Kebon Jeruk 252, Semarang 225, Bandung 212, Malang 145, Balikpapan 116, PIK Test 3). Seluruh **Secondary, Junior College, dan Kindergarten (269 siswa cohort) tidak ada di warehouse precompute**. Untuk user di level itu, dashboard "Student Performance Summary" dkk **benar-benar kosong** — ini kandidat kuat penyebab "several items fail to display data". Selisih 1.504 vs 1.685 siswa Primary di prod (181) menunjukkan ETL memakai filter sendiri (OQ-AR-13).

Tabel `student_report` **tidak punya kolom `status`** (kolom: `id, student_id, class_year_id, created_at, updated_at, deleted_at, src_id, src_db, migrated_at, can_view_certificates`). `report_status` hanya muncul di `view_ebadge_summary` (enum `student_ftp_conduct_report_status_enum`, nilai `1`=PROGRESS, `2`=DONE) dan **tidak** dipakai untuk memfilter dashboard. Karena itu dashboard **tidak** menyaring berdasarkan finalisasi laporan.

Inventaris 27 view `view_*` dan ketergantungannya (dihitung via `pg_get_viewdef`, 2026-12-14):

| View | Baca `report` final? | Pakai `student_report`? | Pakai `learning_indicator_grade`? |
|---|---|---|---|
| `view_lo_analytics` | tidak | ya (link table) | ya |
| `view_lo_grade`, `view_lo_mark_summary`, `view_lo_certificate`, `view_primary_awardees` | tidak | ya | ya |
| `view_ebadge_summary` | tidak | ya (+ `report_status`) | tidak |
| `view_cca_grade`, `view_ftp_grade`, `view_leaps_remarks` | tidak | ya | tidak |
| `view_name`, `view_p3_6_mark`, `view_progress_awards`, `view_sb_score` | **ya (4 view)** | ya | tidak |
| `view_sve_item_analysis*` | tidak | tidak | tidak |
| `view_student_attendance_*`, `view_total_students`, `view_p3_mark`, dll. | tidak | tidak | tidak |

**Kesimpulan data**: hanya **4 dari 27 view** membaca tabel `report` final. 12 dari 25 dashboard justru tidak menyentuh `view_*` sama sekali dan membaca precompute `aisb_*` yang **hanya berisi Primary**. P3–P6 tampil karena warehouse mencakup Primary penuh (1.504 siswa), tetapi **Secondary/JC/Kindergarten (269 siswa) tidak punya dashboard** — inilah "item tidak menampilkan data" yang sesungguhnya. Keluhan "hanya muncul setelah finalisasi" bukan karena penantian status final, melainkan kombinasi cakupan warehouse + join view yang tidak lengkap.

Statistik kelengkapan & freshness prod (2026-12-14) — basis populasi:

| Fakta | Angka |
|---|---|
| Siswa live (`student.deleted_at IS NULL`) | 14.846 |
| Siswa punya `current_class_year_id` | 6.942 |
| **Cohort tahun ajaran aktif 2026/2027 (AY id 27)** | **1.773** |
| Cohort 2026/2027 **tanpa `student_report`** | **214 (12,1%)** |
| Cohort 2026/2027 **tanpa `grade` sama sekali** | **729 (41,1%)** |
| Cohort 2026/2027 tanpa `learning_indicator_grade` (LIG) | 1.230 (hanya 543 punya LIG) |
| Cohort 2026/2027 anggota `banding` (guru-mapel) | 1.594 (89,9%) |
| **Siswa yang benar-benar tampil di `view_lo_analytics` untuk 2026/2027** | **541 (30,5% cohort)** |
| `view_lo_analytics` siswa per AY | 2026/27 **541**, 2025/26 **501**, 2024/25 **477** |
| `report` total baris | 57.159 |
| `report` dibuat 7 hari terakhir | 1.004 |
| `report` terakhir dibuat | 2026-12-12 04:49 |
| `report` terakhir diubah | 2026-12-14 05:42 |
| `grade` baris live | 1.561.945 |
| `grade` diubah 7 hari terakhir | 1.875 |
| `grade` terakhir diubah | 2026-12-11 03:38 |
| `student_report` total | 17.129 (1 sampai 7 baris per siswa; mayoritas 4–5 baris historis) |
| `learning_indicator_grade` baris | 120.458 (116.014 punya `mark`; 0 baris tanpa `student_report_id`) |
| Lag `grade`→`report` (n=3.193) | median **21,9 hari**, p95 **75,4 hari**, maks **995,1 hari** |
| Matview di DB | tidak ada (`pg_matviews` kosong) |

Funnel populasi cohort 2026/2027 (setiap tahap menghitung siswa unik yang lolos **semua** filter sebelumnya):

| Tahap filter di `view_lo_analytics` | Siswa lolos | Hilang di tahap ini |
|---|---|---|
| Basis: cohort AY aktif | 1.773 | — |
| + punya `student_report` | 1.559 | 214 |
| + punya `learning_indicator_grade` dengan `mark IS NOT NULL` | **542** | **1.017** ← penyebab dominan |
| + anggota `banding` (guru-mapel) | 542 | 0 (irisan; 179 siswa non-banding sudah gugur di tahap LIG) |
| + `subject_year`/`classroom`/homeroom ber-join | 541 | 1 |

Penyebab dominan bukan `student_report` (hanya memotong 214), melainkan **`learning_indicator_grade`**: hanya 542 dari 1.773 siswa cohort punya LIG. Ini **terdistribusi per level**, bukan acak:

| Level | Cohort (prod) | Di `aisb_grade_cat_27` | Punya LIG | Punya `grade` |
|---|---|---|---|---|
| Primary 1 | 305 | **278** | 278 | 29 |
| Primary 2 | 289 | **258** | 265 | 0 |
| Primary 3 | 265 | **246** | 0 | 251 |
| Primary 4 | 250 | **228** | 0 | 234 |
| Primary 5 | 264 | **237** | 0 | 244 |
| Primary 6 | 312 | **257** | 0 | 265 |
| Secondary 1–4 Express | 34 | **tidak ada** | 0 | 15 |
| Kindergarten/Nursery/Pre-Nursery | 46 | **tidak ada** | 0 | 0 |
| Junior College | 8 | **tidak ada** | 0 | 6 |

Dua sistem penilaian hidup berdampingan: **P1–P2 memakai LIG** (278/265 siswa), **P3–P6 memakai `grade`** (234–265 siswa). `view_lo_analytics` hanya membaca LIG sehingga kehilangan P3–P6, **tetapi view itu tidak dipakai dashboard**. Yang benar-benar tampil adalah `aisb_grade_cat` (Primary) dan `view_*` lain; populasi yang benar-benar tidak terwakili adalah **Secondary + JC + Kindergarten (88 siswa cohort)**, plus TK yang belum punya penilaian sama sekali.

**Kesimpulan data**: guru menginput nilai ke `grade`/LIG secara berkelanjutan; data prod dan replika warehouse identik. Keluhan "data tidak muncul" berakar pada (1) **dashboard tidak mencakup Secondary/JC/Kindergarten** karena precompute `aisb_*` hanya Primary, (2) **join view** yang memotong siswa di dashboard berbasis `view_*`, dan (3) **tidak ada freshness label/refresh** sehingga user tidak tahu kapan terakhir diperbarui.

### 2.3 Inventaris analytic item (master `analytic` table)

| Type | Nama portal | Live item | Soft-deleted | Catatan |
|---|---|---|---|---|
| 1 | AB / Admin Branch | 18 | 17 | Ada duplikasi: 17 code lama di-soft-delete, diganti code baru (mis. `1`→`33`, `2`→`29`, `3`→`37`, `5`→`41`, `7`→`35`, `12`→`27`, `13`→`30`, `14`→`32`, `16`→`36`). Sisa duplikat code `0` (id 28 & 31, dua-duanya deleted). |
| 2 | Principal | 23 | 1 | 23 code unik, bersih. |
| 3 | Head of Department | 19 | 0 | 19 code unik, bersih. |

Total **60 item live**. Detail nama per code ada di `notes.md` (lampiran inventory).

### 2.4 Batasan platform Metabase (terverifikasi)

- Versi **v0.65.2.1** (2026-10-27).
- `token-features`: `embedding: false`, `embedding_simple: false`, `embedding_sdk: false`, `cache_granular_controls: false`, `cache_preemptive: false`, `whitelabel: false`, `audit_app: false`, `advanced_permissions: false`.
- Artinya: **static embedding (JWT) tetap berfungsi** karena itu fitur OSS gratis, tetapi **granular cache control berbayar tidak tersedia**. Kita tidak bisa set "cache TTL per card" lewat UI Pro. Solusi harus di level query (`#refresh=`) atau infrastruktur (proxy/endpoint sendiri).
- `card 185` (`Primary Awadees`): `cache_ttl = null`, `collection_id = 11`, `enable_embedding = false`, `database_id = 3`.
- Host lama `52.221.191.10:3000` (HTTP) **tidak reachable** dari jaringan dev; host yang hidup adalah `https://analytics.binabangsaschool.dev` (port 80 juga diblokir, hanya 443).

### 2.5 Temuan keamanan (harus diperbaiki, bukan opsional)

`VITE_APP_ANALYTIC_SECRET_KEY` adalah **embedding secret** Metabase yang di-bundle ke JavaScript publik. Siapa pun yang membuka DevTools bisa menandatangani JWT untuk **dashboard mana pun** dan parameter apa pun (termasuk campus lain). Ini adalah kebocoran secret, bukan sekadar arsitektur buruk. Perbaikan masuk scope v1.

## 3. Masalah (Problem Statement)

| # | Masalah | Dampak | Bukti |
|---|---|---|---|
| P-A | Precompute `aisb_*` hanya Primary (1.504 siswa); **88 siswa** Secondary/Kindergarten/JC (34+46+8) tidak punya dashboard | Seluruh jenjang di luar Primary melihat dashboard kosong | 2.2, `_prog.json`, `_level_prog.py` |
| P-B | View berbasis `student_report`+LIG memotong populasi (contoh `view_lo_analytics` 541/1.773); 4 dashboard membaca `report` final dengan lag median 21,9 hari | Angka dashboard tidak mencerminkan input guru terbaru | 2.2, `_funnel.py`, `_snapshot_lag.py` |
| P-C | Tidak ada auto-refresh / freshness / recovery di iframe | "Items fail to display updated data"; tab lama menampilkan data basi | `PrincipalAnalytic.jsx:154-168` tanpa polling |
| P-D | 41,1% siswa cohort belum punya `grade`; UI tidak membedakan "belum diinput" vs "bug" | User menyimpulkan fitur rusak padahal data kosong | 2.2, `_canonical.py` |
| P-E | Embedding secret bocor di client bundle | Risiko data lintas campus | `client.config.js:9`, `SignJWT` di browser |
| P-F | Iframe hardcoded `height={1200}` | Dashboard panjang terpotong, item "tidak muncul" | `PrincipalAnalytic.jsx:159` |
| P-G | Data duplikat di master `analytic` (type 1) | Dropdown menampilkan/menyembunyikan item tak konsisten | 2.3 (inventaris) |
| P-H | Error handling iframe minimal | User hanya lihat "Failed to load" tanpa aksi | `PrincipalAnalytic.jsx:144-152` |
| P-I | Tidak ada indikator cakupan per jenjang | User tidak tahu dashboard tidak mencakup level-nya | 2.2 |

## 4. Tujuan & Non-Tujuan

### Tujuan v1
1. Data analitik **near-real-time ≤5 menit** untuk minimal KPI strip utama (di-query ulang, tanpa cache).
2. **Menyingkap cakupan yang hilang**: KPI strip menampilkan coverage card yang jujur — (a) cakupan per jenjang di dashboard (Primary ter-cover, Secondary/JC/TK tidak), dan (b) cohort yang belum punya `grade`. User langsung tahu *mengapa* suatu item kosong.
3. Freshness terlihat jelas di UI ("Diperbarui X lalu" + tombol Refresh).
4. Secret embedding tidak lagi berada di client.
5. Tidak ada item dashboard yang "hilang" karena masalah layout.
6. Menyediakan jalur migrasi (v2): menambah jenjang ke precompute `aisb_*` dan/atau memperbaiki join view `student_report`/`report`.

### Non-tujuan v1
- Backfill `student_report`/grade untuk siswa cohort yang belum lengkap (dikerjakan tim data terpisah; lihat OQ-AR-06).
- Full native rebuild seluruh 60 analytic item.
- Live streaming per detik (websocket/SSE).
- Menulis ulang view `report`→`grade` untuk seluruh 27 view (fase F2, hanya 3–5 view prioritas).
- Menyatukan skema LIG (P1–P2) dengan `grade` (P3–P6) dalam satu view (v2, lihat OQ-AR-07).
- Teacher/student portal analytics.

## 5. Requirement

### 5.1 Functional (FR)

| ID | Requirement | Prioritas |
|---|---|---|
| FR-01 | Setiap halaman analytics menampilkan label freshness: "Diperbarui {n} menit lalu" + tombol Refresh | Must |
| FR-02 | Auto-refresh data saat tab aktif, interval 60 detik, berhenti saat tab hidden (`document.visibilityState`) | Must |
| FR-03 | KPI strip di atas iframe (native React) menampilkan minimal 6 metrik operasional dari data live | Must |
| FR-04 | KPI strip query ke endpoint backend baru `GET /v1/analytics/kpi`, bukan Metabase | Must |
| FR-05 | Backend menandatangani JWT embed; client hanya menerima token dengan TTL ≤5 menit | Must |
| FR-06 | Token di-scope ke satu dashboard + satu campus user; tidak bisa dipakai untuk dashboard/campus lain | Must |
| FR-07 | Iframe dikirim `#refresh=...` (cache-bypass) atau di-reload saat Refresh ditekan | Must |
| FR-08 | Tinggi iframe mengikuti konten (`postMessage` resize listener), minimal 1200px | Must |
| FR-09 | Error state menampilkan tombol "Coba lagi" + kontak support, bukan hanya teks | Should |
| FR-10 | Endpoint `GET /v1/analytics/items` mengembalikan item live saja (menyembunyikan duplikat soft-deleted) | Must |
| FR-11 | KPI strip punya fallback: jika backend gagal, iframe tetap tampil, strip menampilkan "data tidak tersedia" | Should |
| FR-12 | Setiap KPI menyertakan `as_of` timestamp dari DB (`now()` saat query) | Must |
| FR-13 | KPI strip menampilkan **coverage card per jenjang**: berapa siswa cohort aktif per level dan apakah level itu punya dashboard (Primary: ter-cover; Secondary/JC/TK: belum) | Must |
| FR-14 | Jika ada level tanpa dashboard atau coverage grade < 95%, tampilkan banner kuning dengan CTA "Lihat siswa yang belum ter-cover" | Should |
| FR-15 | KPI K3/kelas & K6/report diberi label eksplisit "bergantung kelengkapan report" agar user tahu batasan definisi | Must |
| FR-16 | Bila level user tidak punya dashboard (Secondary/TK/JC), tampilkan empty-state informatif: "Dashboard untuk jenjang ini belum tersedia" + CTA lihat KPI operasional | Must |

### 5.2 Non-Functional (NFR)

| ID | Requirement |
|---|---|
| NFR-01 | Latensi endpoint KPI p95 < 3 detik pada data prod (1,5 juta baris `grade`) |
| NFR-02 | KPI query hanya membaca view/index yang sudah ada; tidak ada full-table scan baru |
| NFR-03 | Token embed tidak pernah muncul di bundle JS; hanya dari response API |
| NFR-04 | Endpoint KPI menegakkan otorisasi campus dari sesi user, bukan dari query param |
| NFR-05 | Auto-refresh tidak menumpuk request (single in-flight guard) |
| NFR-06 | Berfungsi di 3 portal: AB, Principal, HoD |

## 6. Definisi "Real-Time" yang Disepakati

**Near-real-time ≤5 menit**, didefinisikan sebagai:

1. Setiap kali halaman dibuka → data di-query ulang (tanpa cache).
2. Selama tab terlihat → auto-refresh tiap 60 detik.
3. Label freshness selalu tampil.
4. Untuk konten Metabase yang tidak bisa di-bypass cache-nya (karena `cache_granular_controls` tidak tersedia), gunakan param `#refresh=` pada embed URL dan reload iframe pada aksi Refresh manual.

Bukan: streaming detik-per-detik. Jika Ms Lina menuntut detik, itu v2 dan perlu websocket + event bus.

## 7. Arsitektur v1 (Hybrid)

```mermaid
flowchart TB
    subgraph FE["Frontend (bbs client)"]
        A1["Analytics page\n(AB / Principal / HoD)"]
        A2["KPI Strip (React)\n6 metrik live"]
        A3["Freshness badge\n+ Refresh button"]
        A4["Metabase iframe\n(dashboard content)"]
    end
    subgraph BE["Backend (api_nest)"]
        B1["GET /v1/analytics/items"]
        B2["GET /v1/analytics/kpi\n?type=&ay="]
        B3["POST /v1/analytics/embed-token\n{ dashboard_code, type }"]
        B4["AnalyticsService\n(view queries)"]
    end
    subgraph DB["Postgres prod"]
        C1["grade / learning_indicator_grade"]
        C2["view_lo_analytics,\nview_sve_item_analysis,\nview_student_attendance_report"]
        C3["analytic (master)"]
    end
    subgraph MB["Metabase v0.65.2.1"]
        D1["Dashboard {code}"]
    end

    A1 --> B1
    A1 --> B2
    A2 --> B2
    A3 --> B2
    A1 --> B3
    B3 -->|signed JWT, TTL 5m| A4
    A4 --> D1
    B1 --> C3
    B2 --> B4
    B4 --> C1
    B4 --> C2
    D1 --> C1
    D1 --> C2
```

### Alur
1. User buka halaman analytics.
2. FE panggil `GET /v1/analytics/items` (list dashboard) + `GET /v1/analytics/kpi` (strip).
3. FE panggil `POST /v1/analytics/embed-token` → dapat JWT short-lived.
4. FE render iframe dengan token.
5. Timer 60s (hanya saat tab visible) → ulang step 2 dan reload iframe jika stale.
6. Refresh manual → ulang step 2 + reload iframe.

## 8. KPI Strip v1 — 6 metrik live + coverage card

Dipilih karena berbasis `grade`/`learning_indicator_grade`/`attendance` (live), bukan `report`. Semua query divalidasi terhadap prod pada 2026-12-14 dan lulus.

| KPI | Sumber | Agregasi | Nilai prod (2026-12-14) | p50 | Alasan |
|---|---|---|---|---|---|
| K1 Students with grades updated today | `grade.updated_at` | `count(DISTINCT student_grade_id)` | **0** (hari libur/akhir pekan) | 483 ms | Aktivitas input guru hari ini |
| K2 Grades entered last 7 days | `grade.updated_at` | `count(*)` | **1.797** | 393 ms | Volume kerja mingguan |
| K3 Classes with zero grade entry this week | `class_year` anti-join `grade`, AY aktif | `count(*)` | **155** | 63–528 ms | Titik intervensi utama |
| K4 LO assessments entered last 7 days | `learning_indicator_grade.created_at` | `count(*)` | **1.927** | 49 ms | Cakupan asesmen LO |
| K5 Attendance recorded today | `attendance.date = CURRENT_DATE` | `count(*)` | **3** | 37 ms | Kehadiran live |
| K6 Reports pending finalization | `student_report` tanpa `report` | `count(*)` | **10.329** | 37 ms | Menjelaskan kenapa report tidak segar |
| **C1 Coverage jenjang** | cohort per level vs level yang punya dashboard/precompute | `per_level[]` | Primary 1.685 ter-cover (precompute, beda basis); Secondary 34 + TK 46 + JC 8 = **88 tidak** | ~200 ms | Menjawab P-A langsung |
| **C2 Coverage nilai** | cohort punya `grade` vs total | `with_grade/total` | **1.044 / 1.773 (58,9%)**; 543 punya LIG | ~150 ms | Menjawab P-D |

K3 memakai CTE `current_ay` (`academic_year` dengan `term1_start_date <= now()` diurutkan `year DESC LIMIT 1` → saat ini AY id 27, 2026/2027) dan `class_year.active_status = '1'` (enum: `1`=active, `2`=inactive). Tanpa CTE ini query mengembalikan 1.978 kelas (semua AY) — nilai salah.

**Total p50 sequential endpoint = 1.061–1.141 ms** di dua run terpisah (K1 483 ms dominan; K3 bervariasi 63–528 ms tergantung plan cache), keduanya jauh di bawah NFR p95 < 3 detik.

K6 dan C1 sengaja ada: memberi middle management penjelasan eksplisit bahwa sebagian dashboard bergantung pada kelengkapan `student_report`/`grade` — menjawab akar keluhan P-A/P-B tanpa menunggu tim data backfill.

## 9. API Contract

Detail lengkap di `api-contract.md`. Ringkas:

```
GET  /v1/analytics/items?type=PRINCIPAL
  -> { items: [{ code, name }], as_of }
       code = id dashboard Metabase (integer); unik per type, boleh sama antar type

GET  /v1/analytics/kpi?type=PRINCIPAL[&academic_year_id=27]
  -> { as_of, academic_year, kpis: { 6 key }, coverage: { covered, total, pct, with_lig, ... } }

GET  /v1/analytics/coverage[?academic_year_id=27]
  -> { academic_year, by_level: [...], uncovered_count }

POST /v1/analytics/embed-token
  body: { dashboard_code: 2, type: "PRINCIPAL" }
  -> { token, expires_in: 300, iframe_url }
```

Campus **tidak** dikirim sebagai parameter — selalu diturunkan dari sesi user.

## 10. Perubahan Backend

1. Modul baru `src/modules/analytics` (jangan campur dengan `analytic` yang sudah ada — `analytic` adalah CRUD master data).
2. `AnalyticsService` dengan 6 query KPI + coverage; semua read-only.
3. `EmbedTokenService` memakai `jose`/`jsonwebtoken` server-side, secret dari env `METABASE_EMBEDDING_SECRET`, TTL 300 detik, payload `{ resource: { dashboard }, params: { campus }, exp }` dengan campus dari sesi.
4. `GET /v1/analytics/items` memfilter `deleted_at IS NULL` per `analytic_type`. **Tidak** memakai `DISTINCT ON (analytic_type, code)` — code sudah unik per type, dan code yang sama antar type memang dashboard yang sama untuk portal berbeda.
5. Cache KPI in-memory 30 detik (bukan Redis) untuk menahan auto-refresh 60s × jumlah user; cache key = type + AY + campus set.

## 11. Perubahan Frontend

1. Komponen baru `AnalyticsKpiStrip` — 6 kartu, skeleton loading, error fallback.
2. Komponen baru `AnalyticsFreshness` — "Diperbarui X lalu" + Refresh.
3. Hook baru `useAnalyticsData` — fetch + 60s interval + visibility guard + single in-flight.
4. Ganti `SignJWT` di browser → `POST /v1/analytics/embed-token`.
5. Iframe: hapus `height={1200}` tetap, pakai `postMessage` resize atau `min-height` + auto height.
6. Hapus `VITE_APP_ANALYTIC_SECRET_KEY` dari build config dan semua `client.config.js` portal.

## 12. Perbaikan Data (P-G)

- Master `analytic` type 1: 17 baris soft-deleted sudah punya pengganti live; endpoint `items` cukup memfilter `deleted_at IS NULL` per type.
- Baris `code = 0` (id 28, 31) dua-duanya deleted — aman diabaikan.
- Tidak ada migrasi destruktif. Cukup filter di query.

## 12a. Rekomendasi perbaikan view (v2, bukan v1)

Akar P-A bukan finalisasi report, melainkan join. Rekomendasi untuk fase F2:
1. Ganti `JOIN student_report` menjadi `LEFT JOIN` (atau join ke `student`/`class_year` langsung) agar siswa tanpa `student_report` tetap muncul.
2. Pisahkan LO analytics (LIG, P1–P2) dari grade analytics (`grade`, P3–P6); jangan paksa satu view untuk dua skema penilaian.
3. Tambahkan kolom `academic_year` eksplisit dan wajibkan filter AY di dashboard, supaya angka multi-tahun tidak tercampur.
4. Kandidat view baru `view_cohort_coverage` (lihat `schema.md` §8) untuk coverage card yang akurat per level.

## 13. Metrik Keberhasilan

| Metrik | Baseline | Target v1 |
|---|---|---|
| Waktu data tertinggal (lag) | median 21,9 hari (snapshot `report` vs `grade`) | ≤5 menit untuk KPI live; label eksplisit untuk kartu iframe |
| Cakupan jenjang di dashboard | Primary 1.504; Secondary/TK/JC 88 siswa tanpa dashboard | banner/empty-state selalu terlihat; cakupan penuh di v2 |
| Cakupan nilai cohort | 1.044 / 1.773 (58,9%) punya `grade` | coverage card terlihat; naik via input guru |
| Analytics page visit per minggu (middle management) | TBD — perlu instrumentasi | +50% dalam 4 minggu |
| "Failed to load" rate | TBD | <2% |
| Secret di bundle | ada | 0 |
| Item dashboard terpotong | ada (hardcoded height) | 0 |

Instrumentasi minimal: log page view + refresh click + error state + empty-state jenjang ke analytics event.

## 14. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Query KPI berat di prod | DB lambat | Batasi ke 6 KPI, index existing, cache 30s, p95 < 3s |
| Metabase cache Pro tidak tersedia | Data iframe tetap bisa basi | Pakai `#refresh=` + reload manual; jangka panjang v2 native |
| Secret rotation | Embed lama mati | Rotasi terkontrol, token TTL pendek |
| Definisi KPI berbeda dari Metabase | Angka tidak konsisten | Dokumentasikan definisi; KPI strip diberi label "operational" dan iframe "official report" |
| User Secondary/JC/TK tetap melihat dashboard kosong | Keluhan berulang | Empty-state jenjang (FR-16) + banner; perluasan ETL di v2 |
| Data KPI (live) berbeda dari dashboard iframe (snapshot) | User bingung angka mana yang benar | Label "operational KPI" vs "official report"; `as_of` di keduanya |
| Butuh dua koneksi DB (prod + warehouse) | Kompleksitas backend | DataSource read-only terpisah; fallback EC-13 opsi C |
| ETL precompute `aisb_*` tertinggal/berubah | Angka dashboard melenceng tanpa terlihat | `as_of` + freshness card; monitoring job ETL |

## 15. Fase

| Fase | Isi | Exit criteria |
|---|---|---|
| F1 (v1) | KPI strip 6 metrik, freshness, auto-refresh, embed-token server-side, fix height | 3 portal live, p95 < 3s, secret hilang dari bundle |
| F2 | Perluas precompute `aisb_*` ke Secondary/JC; migrasi 3–5 dashboard utama dari report→grade view | Dashboard mencakup semua jenjang; data live untuk item prioritas |
| F3 | Native rebuild item yang paling sering dipakai | Tidak ada iframe untuk item prioritas |
| F4 | Streaming realtime (jika benar-benar dibutuhkan) | Event bus + SSE |

## 16. Open Questions

Lihat `notes.md` (OQ-AR-01 s/d OQ-AR-13), termasuk: owner ETL/precompute, definisi coverage, pemilih campus, auto-refresh iframe, backfill siswa, penyatuan LIG vs grade, perluasan jenjang, selisih 1.504 vs 1.685 siswa Primary, dan target release.
