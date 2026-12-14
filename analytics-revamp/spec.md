---
feature: Analytics Revamp (Smartbag Analysis)
slug: analytics-revamp
status: draft
author: OpenClaude
date: 2026-12-14
target_release: TBD
owners: [ihsan]
---

# Spec — Analytics Revamp (Smartbag Analysis)

> Dokumen engineer-facing. Untuk latar belakang bisnis dan bukti data, lihat `prd.md`. Untuk kontrak endpoint lihat `api-contract.md`; untuk kasus tepi lihat `edgecases.md`; untuk pertanyaan terbuka lihat `notes.md`.

## Overview

Fitur analysis Smartbag saat ini = iframe ke Metabase yang di-JWT-sign **di browser**. Keluhan Ms Lina ("tidak realtime, item tidak menampilkan data terbaru, tim berhenti memakai") berakar pada tiga hal terukur: (1) 12 dari 25 dashboard membaca precompute `aisb_*` yang **hanya berisi Primary** (1.504 siswa) sehingga Secondary/JC/TK (88 siswa cohort) melihat dashboard kosong, sementara view berbasis `student_report`+LIG memotong populasi (contoh `view_lo_analytics` 541/1.773); (2) snapshot `report` tertinggal **median 21,9 hari** dari `grade` di dashboard yang membacanya; (3) UI tidak punya polling, freshness label, atau recovery.

Solusi v1 bersifat **hybrid dan inkremental**: pertahankan Metabase sebagai kanvas dashboard, tetapi tambahkan (a) **KPI strip native** yang query DB langsung (near-real-time, ≤5 menit), (b) **coverage card** yang menyingkap populasi hilang secara jujur, (c) **backend-signed embed token** sehingga secret keluar dari bundle, dan (d) **freshness + auto-refresh + error recovery** di UI. Fase v2 migrasi view per-dashboard ke data live dan menyatukan skema LIG/grade.

## Problem / Motivation

Keluhan user dipetakan ke cacat teknis, diverifikasi lewat akses live Metabase (OAuth MCP) dan DB, 2026-12-14:

| Keluhan user | Cacat teknis | Bukti |
|---|---|---|
| "several items fail to display data" | Precompute `aisb_*` hanya Primary (1.504 siswa); Secondary/TK/JC (88 siswa cohort) tidak punya dashboard | `dashboard-inventory.md`, `_prog.json` |
| "items fail to display updated data" | View berbasis `student_report`+LIG memotong populasi (541/1.773); dashboard berbasis `report` final stale median 21,9 hari | `_funnel.py`, `_snapshot_lag.py` |
| "only accessible after reports are finalized" | 4 dashboard membaca `report` final; tidak ada indikator "data sebagian" | `_view_report_deps.py` |
| "team abandoned the feature" | Iframe tanpa polling/freshness/retry; `height={1200}` hardcoded | `PrincipalAnalytic.jsx:42-75,144-159` |

Koreksi penting: prod dan replika warehouse **identik** di level `grade` (`count=1.566.065`, `max(updated_at)` sama) — staleness bukan dari ETL. View **tidak** memfilter status finalisasi (`student_report` tak punya kolom `status`). `view_lo_analytics` yang sempat jadi dasar analisis ternyata **tidak dipakai kartu mana pun**; dashboard mayoritas membaca precompute `aisb_*`. Akar nyata: cakupan jenjang + UX freshness.

## Scope

### In Scope

- Komponen **KPI Strip** native React di tiga portal analytics (AB, Principal, HoD): 6 metrik + 1 coverage card, query ke `GET /v1/analytics/kpi`.
- **Endpoint `GET /v1/analytics/items`** menggantikan pemanggilan list analytic langsung (hanya item live, duplikat soft-delete disembunyikan).
- **Endpoint `POST /v1/analytics/embed-token`** menandatangani JWT embed di server, scope = 1 dashboard + campus user, TTL ≤5 menit.
- **`GET /v1/analytics/coverage`** mengembalikan rincian siswa belum ter-cover per level (untuk banner FR-14).
- **Freshness badge** + tombol Refresh + **auto-refresh 60 detik** (berhenti saat tab hidden).
- **Iframe** menerima `#refresh=` untuk cache-bypass, resize via `postMessage`, error state dengan tombol "Coba lagi".
- Menghapus `analyticSecretKey` dari bundle client (`client.config.js`).
- Migrasi 3 view utama di `bbs/client`. Portal `client-teacher`/`client-student` tidak berubah.

### Out of Scope

- Backfill `student_report`/grade untuk siswa cohort yang belum lengkap (tim data; OQ-AR-06).
- **Menambah jenjang Secondary/TK/JC ke precompute `aisb_*`** (v2; OQ-AR-12). v1 hanya menampilkan banner jujur bahwa level itu belum ter-cover.
- Menyatukan skema LIG vs `grade` menjadi satu view (v2; OQ-AR-07).
- Rewrite seluruh 27 view `report`→`grade` (v2, 3–5 view prioritas).
- Streaming per-detik (websocket/SSE).
- Analytics untuk teacher/student portal.

## User Stories

- **US-1 (Principal)** — Sebagai Principal, saya membuka halaman Analysis dan langsung melihat KPI hari ini (nilai masuk, kelas tanpa input, laporan tertunda) tanpa harus menunggu laporan difinalisasi.
- **US-2 (Principal)** — Sebagai Principal, saya melihat label "Diperbarui 2 menit lalu" dan tahu bahwa data ini segar, atau menekan Refresh untuk memperbarui.
- **US-3 (HoD)** — Sebagai Head of Department, saya melihat coverage card per jenjang dan bisa menelusuri level mana yang belum ter-cover (mis. Secondary/JC belum punya dashboard), sehingga saya tidak salah menyimpulkan fitur rusak.
- **US-4 (AB/Admin)** — Sebagai Admin Branch, saya melihat daftar item analysis tanpa duplikat soft-deleted.
- **US-5 (semua)** — Jika backend KPI gagal, dashboard iframe tetap tampil dan strip menampilkan "data tidak tersedia", bukan halaman kosong.

## Acceptance Criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC-1 | User membuka halaman Analysis | Halaman load | KPI strip menampilkan 6 KPI + coverage card dengan nilai, dan label `as_of` |
| AC-2 | Tab analytics terlihat | 60 detik berlalu | KPI strip fetch ulang; label freshness ter-update; tidak ada request menumpuk (single in-flight) |
| AC-3 | Tab di-background | `visibilityState=hidden` | Auto-refresh berhenti; tidak ada network call |
| AC-4 | User menekan Refresh | Klik | KPI strip fetch ulang **dan** iframe reload dengan token baru + `#refresh=` |
| AC-5 | Backend `/kpi` mengembalikan 500 | Halaman tampil | Iframe tetap tampil; strip menampilkan "data tidak tersedia" + tombol coba lagi |
| AC-6 | Token embed diminta untuk dashboard A | Response | Token hanya valid untuk dashboard A + campus user; dashboard B ditolak dengan 401 |
| AC-7 | Bundle JS diperiksa | Cari `VITE_APP_ANALYTIC_SECRET_KEY` | Tidak ditemukan; tidak ada secret di client |
| AC-8 | Ada level tanpa dashboard atau coverage grade < 95% | Render | Banner kuning dengan CTA "Lihat siswa belum ter-cover" muncul |
| AC-9 | Dashboard lebih panjang dari 1200px | Load | Iframe resize mengikuti konten; tidak ada scroll internal ganda |
| AC-10 | User Secondary/JC/TK membuka analytics | Halaman load | Empty-state "Dashboard jenjang ini belum tersedia" + KPI operasional tampil; tidak ada iframe kosong tanpa penjelasan |
| AC-11 | User Primary membuka dashboard 2 | Halaman load | KPI strip menampilkan `coverage.in_dashboard` konsisten dengan `aisb_grade_cat_27` |

## UI/UX Changes

### Affected Portals
- [x] Admin (`client/`) — `src/views/analytics/{principalAnalytic,abAnalytic,hodAnalytic}/`, `src/config/api/client.config.js`
- [ ] Student (`client-student/`)
- [ ] Teacher (`client-teacher/`)

### Layout KPI Strip

```
┌──────────────────────────────────────────────────────────────────────┐
│ Analysis · Principal                          ⟳ Diperbarui 2 mnt lalu│
├──────────────────────────────────────────────────────────────────────┤
│ [0]            [1.797]         [155]          [1.927]               │
│ Nilai hari ini  Nilai 7 hari    Kelas tanpa     Asesmen LO 7 hari    │
│                                input 7 hari*                         │
│ [3]            [10.329]       [1.040 / 1.773 (58,7%)]               │
│ Kehadiran hari  Laporan        Coverage cohort**                     │
│ ini             tertunda*                                            │
├──────────────────────────────────────────────────────────────────────┤
│ ⚠ Coverage 58,7% — 733 siswa cohort belum punya data. [Lihat]        │
│ * bergantung kelengkapan report   ** butuh student_report + grade    │
├──────────────────────────────────────────────────────────────────────┤
│ ┌──────────────────────────────────────────────────────────────────┐ │
│ │  Metabase iframe (auto-resize, Refresh → reload + token baru)    │ │
│ └──────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
```

Perubahan per file:

- `PrincipalAnalytic.jsx` — tambah `<AnalyticsKpiStrip>`, freshness hook, error boundary, resize listener; hapus `jose` import dan sign-in-browser.
- `ABAnalytic.jsx`, `HoDAnalytic.jsx` — penerapan identik (extract komponen bersama `src/components/analytics/`).
- Komponen baru: `AnalyticsKpiStrip.jsx`, `FreshnessBadge.jsx`, `CoverageBanner.jsx`, `useAnalyticsKpi.js`, `useEmbedToken.js`, `EmbeddedDashboard.jsx`.
- `client.config.js` — hapus `analyticSecretKey` dari export.

## API Changes

| Method | Endpoint | Request | Response | Auth |
|---|---|---|---|---|
| GET | `/v1/analytics/items` | `?type=PRINCIPAL\|AB\|HOD` | `{ items: [{code,name}], as_of }` | JWT user + campus |
| GET | `/v1/analytics/kpi` | `?type=[&academic_year_id=]` | `{ kpis: {...}, as_of, coverage: {...} }` | JWT user (campus dari sesi) |
| GET | `/v1/analytics/coverage` | `[?academic_year_id=]` | `{ by_level: [...], uncovered_count }` | JWT user |
| POST | `/v1/analytics/embed-token` | `{ dashboard_code: int, type }` | `{ token, expires_in, iframe_url }` | JWT user + campus; validasi `(type, code)` milik role |

Detail payload lengkap di `api-contract.md`.

## Database Changes

- **Tidak ada perubahan skema** di v1. Semua query membaca tabel/view yang sudah ada.
- Kandidat index (ukur dulu, jangan prematur): `grade(updated_at) INCLUDE(deleted_at)`; `learning_indicator_grade(academic_year_id, student_id)`; `student_report(student_id)`; `class_year(academic_year_id, active_status)`.
- View baru untuk v2 (bukan v1): `view_cohort_coverage` yang menyatukan LIG + grade per level.

## Business Rules / Validation

- **Cohort aktif** = `student.deleted_at IS NULL` ∧ `class_year.deleted_at IS NULL` ∧ `class_year.active_status='1'` ∧ `class_year.academic_year_id` = AY aktif (`term1_start_date <= now()` urut `year DESC LIMIT 1`). Saat ini AY id 27 (2026/2027).
- **AY aktif** dihitung DB-side, bukan dari input user, agar bulan depan otomatis pindah.
- **KPI K3** *wajib* memakai CTE `current_ay`; tanpa itu query mengembalikan 1.978 (semua AY) bukan 155.
- **Enum** `class_year.active_status`: `'1'`=active, `'2'`=inactive. Wajib cast (`active_status::text` atau banding dengan literal enum yang benar); jangan `= '1'` tanpa memastikan tipe.
- **KPI K5** memakai `date = CURRENT_DATE` (kolom `attendance.date`), bukan `created_at`.
- **Coverage** = siswa cohort yang punya `student_report` **dan** punya `grade`. Coverage < 95% memicu banner.
- **Token embed**: TTL ≤5 menit; `resource.dashboard` = code yang diminta; `params.campus` = campus dari sesi user (bukan dari request body). Tolak `403` bila pasangan `(type, dashboard_code)` tidak boleh untuk role user.

## Error Handling

| Scenario | Behavior |
|---|---|
| `/kpi` timeout / 5xx | Iframe tetap tampil; strip "data tidak tersedia" + tombol retry; log `analytics.kpi.fetch_error` |
| `/embed-token` 401/403 | Tampilkan "Sesi tidak valid" + tombol login ulang; jangan render iframe |
| `/embed-token` 5xx | "Gagal memuat dashboard" + Coba lagi; jangan expose detail server |
| Iframe `onError` | Error card dengan Coba lagi + kontak support |
| KPI `null` (belum ada data) | Render `0` dengan tooltip "belum ada input", **bukan** spinner abadi |
| Tab hidden | Hentikan polling; resume saat visible |
| Request overlap (slow backend) | Abort prior in-flight sebelum fetch baru |

## Dependencies

- **Metabase v0.65.2.1** — tetap dipakai untuk kanvas iframe; embedding secret dipindah ke backend env.
- **Env backend baru**: `METABASE_EMBEDDING_SECRET`, `METABASE_SITE_URL`, `METABASE_EMBED_TOKEN_TTL` (default 300).
- **Module NestJS baru**: `src/modules/analytics/` (terpisah dari `src/modules/analytic/` yang hanya CRUD master data).
- **DB prod**: read access ke `grade`, `learning_indicator_grade`, `attendance`, `student_report`, `report`, `class_year`, `academic_year`, `student`, `master_level`.
- **DB warehouse (BBS Analytics)**: read-only DataSource baru untuk `coverage.in_dashboard` (`aisb_grade_cat_27`). Jika tidak feasible di v1, lihat EC-13 opsi C.
- **Metabase**: OAuth 2.1 MCP + REST sudah dapat diakses; inventory lengkap di `dashboard-inventory.md`. Sisa keputusan ada di product (`notes.md` OQ-AR-01/12/13), bukan blocker akses.

## Testing Notes

- **Unit**: `EmbedTokenService` — token memuat `resource.dashboard` yang benar; `exp` ≤ now+300; campus dari sesi menang atas body; `(type, code)` asing → 403.
- **Integration (DB read-only)**: 6 KPI + coverage terhadap DB test; bandingkan dengan `_kpi_validate.py` sebagai oracle.
- **FE**: fake timers untuk interval 60s; `visibilityState` mock agar polling berhenti; abort prior in-flight.
- **Manual**: buka 3 portal, cek freshness label, tekan Refresh, cek iframe reload dengan token baru; cari `VITE_APP_ANALYTIC_SECRET_KEY` di `dist/assets/*.js` → harus kosong.
- **Regression**: item soft-deleted tidak muncul di dropdown; code `2` tampil di ketiga portal.
