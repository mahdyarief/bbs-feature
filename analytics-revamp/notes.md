---
feature: Analytics Revamp
slug: analytics-revamp
status: draft
author: OpenClaude
date: 2026-12-14
---

# Notes — Analytics Revamp

Lampiran riset, bukti, dan pertanyaan terbuka. Untuk keputusan produk lihat `prd.md`; untuk kontrak teknis lihat `spec.md` / `api-contract.md`.

## A. Akses Metabase — RESOLVED (OAuth 2.1 + PKCE)

Blocker awal (semua 401) ternyata bukan soal API key. Metabase v0.65.2.1 mengekspos MCP lewat **OAuth 2.1 protected resource**, bukan `X-API-Key`:

- `.well-known/oauth-protected-resource/api/metabase-mcp` → `resource`, `authorization_servers`.
- Dynamic client registration di `/oauth/register` (client `2df6b15c-3256-4725-bebe-d4ea5b1fbcb4`).
- Consent di `/oauth/authorize` (PKCE S256) → callback `127.0.0.1:8765` → token di `/oauth/token`.
- **Penting**: token hanya valid bila request menyertakan `resource=https://analytics.binabangsaschool.dev/api/metabase-mcp` (audience). Scope wajib `agent:content:read` (plus `agent:query:run agent:sql:run agent:search`).
- Token pertama hanya dapat `agent:search` karena consent awal sempit; token final punya 4 scope.
- Tukar token lewat **curl** (bukan Python `urllib`) karena CA bundle Python di mesin ini usang (TLS verify gagal).

Konsekuensi: inventaris kartu **lengkap** sekarang tersedia (`dashboard-inventory.md`, `_inventory.json`, `_resolved.json`). Token disimpan di `_mcp_token.json` (jangan commit; berisi `refresh_token`).

## B. Inventaris analytic item live (dari tabel `analytic`, soft-deleted dikecualikan)

Catatan penting: `code` **adalah id dashboard Metabase** dan dipakai langsung (`resource.dashboard = Number(analyticCode)` di `PrincipalAnalytic.jsx`). Code yang sama muncul di beberapa type **dengan sengaja**: dashboard `2` (Student Performance Summary By Subject) tampil untuk AB, Principal, dan HoD, hanya berbeda daftar per portal. Karena itu `/embed-token` tetap memakai `code` untuk memilih dashboard, tetapi **otorisasi tetap harus memvalidasi bahwa `(analytic_type, code)` adalah item yang memang boleh dilihat role user** — jangan izinkan code apa pun hanya karena ada di tabel.

### type 1 — AB / Admin Branch (18 item)
- `2` — Student Performance Summary (By Subject)
- `3` — Level Performance Summary VS 3-Years Average (By Subject)
- `5` — Component Comparison
- `7` — Component Average VS BBS Benchmark Last 3-Years (Percentile Quartiles)
- `9` — Student Grade Summary P1 - P2 (By Subject)
- `10` — Student Grade Summary P3 - P6 (By Subject)
- `12` — Component Score Tracking 5-Years
- `13` — Cohort Tracking (By Subject)
- `18` — Student Performance Summary (By Weighted Average)
- `19` — Level Performance Summary VS 3-Years Average (By Weighted Average)
- `20` — Cohort Tracking (By Weighted Average)
- `21` — Weighted Average VS BBS Benchmark Last 3-Years (Percentile Quartiles)
- `22` — Weighted Score Tracking 5-Years
- `23` — Weighted Comparison
- `26` — Student Performance Summary (Lower Grade) - LO
- `27` — Student Primary Awardees
- `28` — E Badges Student Result
- `41` — Progress Award

### type 2 — Principal (23 item)
- `2` — Student Performance Summary (By Subject)
- `3` — Level Performance Summary VS 3-Years Average (By Subject)
- `5` — Component Comparison
- `7` — Component Average VS BBS Benchmark Last 3-Years (Percentile Quartiles)
- `9` — Student Grade Summary P1 - P2 (By Subject)
- `10` — Student Grade Summary P3 - P6 (By Subject)
- `12` — Component Score Tracking 5-Years
- `13` — Cohort Tracking (By Subject)
- `18` — Student Performance Summary (By Weighted Average)
- `19` — Level Performance Summary VS 3-Years Average (By Weighted Average)
- `20` — Cohort Tracking (By Weighted Average)
- `21` — Weighted Average Analysis (Percentile Quartiles)
- `22` — Weighted Score Tracking 5-Years
- `23` — Weighted Comparison
- `26` — Student Performance Summary (Lower Grade) - LO
- `27` — Student Primary Awardees
- `28` — E Badges Student Result
- `29` — Student Leaps
- `32` — Co Curricular Activities Grade
- `37` — Student Number
- `40` — Grade Monitoring
- `41` — Weighted Average Comparison
- `42` — Student FTP Score

### type 3 — Head of Department (19 item)
- `2` — Student Performance Summary (By Subject)
- `3` — Level Performance Summary VS 3-Years Average (By Subject)
- `5` — Component Comparison
- `7` — Component Average VS BBS Benchmark Last 3-Years (Percentile Quartiles)
- `9` — Student Grade Summary P1 - P2 (By Subject)
- `10` — Student Grade Summary P3 - P6 (By Subject)
- `12` — Component Score Tracking 5-Years
- `13` — Cohort Tracking (By Subject)
- `18` — Student Performance Summary (By Weighted Average)
- `19` — Level Performance Summary VS 3-Years Average (By Weighted Average)
- `20` — Cohort Tracking (By Weighted Average)
- `21` — Weighted Average Analysis (Percentile Quartiles)
- `22` — Weighted Score Tracking 5-Years
- `23` — Weighted Comparison
- `26` — Student Performance Summary (Lower Grade) - LO
- `27` — Student Primary Awardees
- `28` — E Badges Student Result
- `33` — Co Curricular Activities Grade
- `40` — Grade Monitoring

Total **60 item live**. 17 code lama di type 1 sudah soft-deleted dengan pemetaan: `1`→`33`, `2`→`29`, `3`→`37`, `5`→`41`, `7`→`35`, `12`→`27`, `13`→`30`, `14`→`32`, `16`→`36`. Code `0` (id 28 & 31) dua-duanya deleted.

## C. Ringkasan bukti data (2026-12-14, AY 27 = 2026/2027)

| Metrik | Nilai |
|---|---|
| Siswa live / punya class_year / cohort AY aktif | 14.846 / 6.942 / 1.773 |
| Cohort tanpa `student_report` | 214 (12,1%) |
| Cohort tanpa `grade` | 729 (41,1%) |
| Cohort dengan LIG | 542–543 |
| Tampil di `view_lo_analytics` (AY 27) | 541 (30,5%) |
| Coverage nilai (punya `grade`) | 1.044 / 1.773 (58,9%) |
| Coverage dashboard (`aisb_grade_cat_27`) | 1.504 siswa, Primary saja; 88 siswa Secondary/TK/JC tanpa dashboard |
| Lag `grade`→`report` | median 21,9 hari, p95 75,4, maks 995,1 (n=3.193) |
| `student_report` total | 17.129 (1–7 baris/siswa) |
| `grade` / `learning_indicator_grade` | 1.566.065 / 120.458 (prod dan warehouse identik) |
| KPI p50 (K1–K6) | 0 / 1.797 / 155 / 1.927 / 3 / 10.329; sum p50 1.061–1.141 ms |

Script reproduksi ada di folder ini (`_funnel.py`, `_level.py`, `_level_prog.py`, `_canonical.py`, `_snapshot_lag.py`, `_kpi_validate.py`, `_kpi_timing.py`, `_kpi_c1.py`, `_dup_sr.py`, dll.). Semua read-only via `db.connection.connect(readonly=True)`. Script Metabase MCP (OAuth) dijelaskan di `_evidence.md`.

## D. Open Questions

| ID | Pertanyaan | Kenapa penting | Owner |
|---|---|---|---|
| OQ-AR-01 | ~~Akses Metabase~~ **RESOLVED** (OAuth). Sisa: siapa owner ETL/precompute `aisb_*` untuk menambah jenjang? | Menentukan siapa mengerjakan cakupan Secondary/TK/JC | data team |
| OQ-AR-02 | Apakah KPI strip cukup 6 metrik ini, atau Ms Lina punya daftar metrik prioritas sendiri? | Menentukan apakah strip menjawab keluhan | product |
| OQ-AR-03 | Definisi "coverage" yang dipakai di UI: `student_report` saja, `grade` saja, atau keduanya? (EC-03) | Angka banner berubah drastis | product |
| OQ-AR-04 | Apakah multi-campus user butuh pemilih campus di analytics? (EC-07) | Mempengaruhi token & UI | product |
| OQ-AR-05 | Apakah auto-refresh boleh me-reload iframe, atau hanya KPI strip? (EC-09) | UX vs freshness | product |
| OQ-AR-06 | Siapa & kapan backfill `student_report`/grade untuk 214/729 siswa cohort? | Root cause P-A/P-D tidak hilang tanpa ini | data team |
| OQ-AR-07 | Apakah LIG (P1–P2) dan `grade` (P3–P6) bisa disatukan dalam satu view v2? Skema & semantiknya? | Menentukan v2 migrasi | eng + academic |
| OQ-AR-08 | Berapa lama dual-run (iframe lama + v2) sebelum secret dirotasi? (EC-11) | Keamanan vs risiko downtime | ops |
| OQ-AR-09 | Apakah TK/Nursery (46 siswa) masuk cohort coverage? (EC-12) | Angka coverage | product |
| OQ-AR-10 | Apakah item soft-deleted perlu redirect otomatis ke code pengganti? (EC-10) | Bookmark lama | product |
| OQ-AR-11 | Target release v1? | Mengisi frontmatter `target_release` | product |
| OQ-AR-12 | Apakah precompute `aisb_*` perlu ditambah Secondary/JC/TK di v1, atau cukup banner "belum tersedia"? | Menentukan apakah P-A diperbaiki di v1 atau v2 | product + data |
| OQ-AR-13 | Kenapa `aisb_grade_cat_27` (1.504) ≠ cohort Primary di prod (1.685)? Selisih 181 siswa — filter apa yang dipakai ETL? | Mempengaruhi angka KPI coverage Primary | data team |

## E. Referensi kode

- `smartbag/bbs/client/src/views/analytics/principalAnalytic/PrincipalAnalytic.jsx:42-75,144-159` — sign JWT di browser, iframe `height={1200}`.
- `smartbag/bbs/client/src/views/analytics/abAnalytic/ABAnalytic.jsx:39-53`, `hodAnalytic/HoDAnalytic.jsx:49-66` — pola identik.
- `smartbag/bbs/client/src/config/api/client.config.js:9` — `analyticSecretKey` diekspor ke bundle.
- `smartbag/api_nest/src/modules/analytic/` — CRUD master data (bukan runtime analytics).
- `smartbag/api_nest/src/types/enums/analytic-type.ts` — AB=1, Principal=2, HoD=3.
- `smartbag/api_nest/src/modules/report/report.service.ts:82-95` — `gradeSnapshot`/regenerasi report.
- `smartbag/api_nest/src/modules/grade/grade.service.ts:221-235`, `learning-indicator-grade.service.ts:165` — `ReportService.create()` dipanggil tiap simpan grade.
- `smartbag/api_nest/src/modules/analytic/analytic.controller.ts` — pola controller/`PageMetaDto` untuk ditiru modul baru.
