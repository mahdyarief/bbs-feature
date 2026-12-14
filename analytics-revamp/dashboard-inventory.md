---
feature: Analytics Revamp
slug: analytics-revamp
status: verified
author: OpenClaude (via Metabase MCP, OAuth)
date: 2026-12-14
source: analytics.binabangsaschool.dev (Metabase v0.65.2.1), database 2 (BBS Analytics) & 3 (BBS Prod)
---

# Dashboard Inventory — apa yang Metabase tampilkan sekarang

Diambil live via MCP `get_content` + resolusi rekursif `{{#card}}` untuk **25 dashboard / 45 kartu unik**. Ini menjawab langsung pertanyaan awal: *"Metabase bisa view dashboard apa aja"*.

## Ringkasan

| DB | id | Jenis | Dashboard | Kartu |
|---|---|---|---|---|
| **BBS Analytics** (warehouse) | 2 | Replika prod + precompute `aisb_*` | 12 | 31 |
| **BBS Prod** | 3 | DB aplikasi live + `view_*` | 13 | 14 |

Warehouse dan prod **identik** di level `grade` (`count=1.566.065`, `max(updated_at)=2026-12-11T03:38:35Z` di keduanya).

## Dashboard per portal (dari master `analytic`)

| Code | Dashboard | Sumber | Dipakai portal |
|---|---|---|---|
| 2 | Student Performance Summary (By Subject) | aisb_grade_cat | AB, Principal, HoD |
| 3 | Level Performance Summary VS 3-Years (By Subject) | aisb_grade_cat_level | AB, Principal, HoD |
| 5 | Component Comparison | aisb_grade_cat_level | AB, Principal, HoD |
| 7 | Component Avg VS BBS Benchmark 3-Years | aisb_grade_cat_level | AB, Principal, HoD |
| 9 | LO Grade | view_lo_grade (Prod) | AB, Principal, HoD |
| 10 | P3–6 Grade | view_p3_6_mark (Prod) | AB, Principal, HoD |
| 12 | Component Score Tracking 5-Years | model → aisb_* (Analytics) | AB, Principal, HoD |
| 13 | Cohort Tracking (By Subject) | level_input + aisb_* | AB, Principal, HoD |
| 18 | Student Performance Summary (By Weighted Average) | aisb_grade_cat_s | AB, Principal, HoD |
| 19 | Level Performance Summary VS 3-Years (Weighted) | aisb_grade_cat_level | AB, Principal, HoD |
| 20 | Cohort Tracking (By Weighted Average) | level_input | AB, Principal, HoD |
| 21 | Weighted Average VS BBS Benchmark 3-Years | aisb_grade_cat_level_s | AB, Principal, HoD |
| 22 | Weighted Score Tracking 5-Years | model → aisb_* | AB, Principal, HoD |
| 23 | Weighted Comparison | aisb_grade_cat_level_s | AB, Principal, HoD |
| 26 | Student Performance Summary (Lower Grade) - LO | aisb_* / Prod | AB, Principal, HoD |
| 27 | Primary Awardees | view_primary_awardees (Prod) | AB, Principal, HoD |
| 28 | E Badges Student Result | view_ebadge_summary (Prod) | AB, Principal, HoD |
| 29 | Student Leaps | Prod (leaps view) | Principal |
| 33 | CCA Grade | Prod (cca view) | AB, HoD |
| 36 | Number of Student Classroom | Prod | AB, Principal, HoD |
| 37 | Student Summary | Prod (student/class_year) | AB, Principal |
| 40 | Monitoring Grade | Prod (grade/class_year) | Principal, HoD |
| 41 | Progress Award | view_progress_award_* (Analytics) | AB, Principal |
| 42 | Student FTP Score | aisb_* (Analytics) | Principal |
| 43 | Breakdown LO Award | Prod | Principal |

Master `analytic` punya 60 baris live; dashboard unik = 25. Beberapa code master (mis. `26` type 2) menunjuk dashboard yang sama dengan portal lain (code dipakai lintas type dengan sengaja).

## Komposisi kartu per dashboard (dengan ceruk)

### DB Warehouse (aisb_*) — hanya Primary
- **2** (7 kartu, tabs Level/Class/Student): `aisb_grade_cat`. Termasuk kartu nested `{{#72-score-by-level}}`, `{{#39-score-by-classroom}}`.
- **3, 5, 7, 19, 21, 23**: `aisb_grade_cat_level(_s)`. Distribusi nilai & benchmark 3 tahun.
- **18** (8 kartu): `aisb_grade_cat_s`, `level_input` (cohort). Weighted average.
- **13, 20**: `level_input` + aisb (cohort tracking).
- **12, 22**: model/precompute 5-years.
- **41**: `view_progress_award_level/classroom` (warehouse).
- **42**: `Q_FTP_SCORE_1..4` (aisb).

### DB Prod (view_*) — populasi campuran
- **9** (1 kartu): `view_lo_grade` → P1–P2 (LIG).
- **10** (1 kartu): `view_p3_6_mark` → P3–P6.
- **26** (8 kartu): LO lower-grade, multi view.
- **27** (4 kartu): `view_primary_awardees`.
- **28** (2 kartu): `view_ebadge_summary` (punya `report_status` enum, tidak difilter).
- **29, 33, 36, 37, 40, 43**: Prod langsung (`student`, `class_year`, `grade`, view spesifik).

## Poin yang harus dibawa ke PRD

1. **Cakupan jenjang**: `aisb_grade_cat_27` = 1.504 siswa, **Primary saja**. Secondary (34), Kindergarten/Nursery (46), JC (8) **tidak punya dashboard**. Dashboard utama dkk kosong untuk mereka.
2. **View berbasis student_report+LIG** (`view_lo_analytics`) memotong populasi, tetapi **tidak dipakai kartu mana pun** — pelajaran arsitektural, bukan bukti langsung.
3. **`view_p3_6_mark` membaca tabel `report` final** → lag median 21,9 hari.
4. **Tidak ada freshness label** di Metabase; `card 185` `cache_ttl = null`.
5. **Dua DB** bisa membingungkan tim: perbaikan harus jelas menyentuh warehouse (ETL/precompute) atau prod (view).

## Batasan pengukuran
- `browse_data.list_tables` mengembalikan maks 50 baris; total tabel warehouse = 392 (dipakai `information_schema`).
- Kartu dengan `query_summary` non-SQL (model + variable) di-resolve manual / dibiarkan "model".
- Nama tabel di `_resolved.json` berasal dari regex pada `query_summary`; kartu `native SQL` dengan nested `{{#id}}` di-resolve rekursif, tetapi kartu berbasis model GUI tidak selalu mencantumkan tabel.
