---
feature: Analytics Revamp
slug: analytics-revamp
status: draft
author: OpenClaude
date: 2026-12-14
---

# Schema Notes — Analytics Layer

Ringkasan tabel & view yang relevan untuk analytics, agar engineer tidak perlu menebak. Semua diverifikasi lewat `information_schema`, `pg_get_viewdef`, dan Metabase MCP pada 2026-12-14.

## 0. Dua database

| DB | Metabase id | Isi | Koneksi dari backend |
|---|---|---|---|
| **BBS Analytics** (`db_analytic`, warehouse) | 2 | Replika prod (392 tabel) + precompute `aisb_grade_cat*` / `aisb_grade_cat_level*` / `aisb_grade_cat_class*` per tahun (`_14`…`_27`), 402 objek total | **belum ada** (perlu DataSource read-only baru) |
| **BBS Prod** (`binabangsa_prod_mig_v01`) | 3 | DB aplikasi live; semua `view_*` di sini | TypeORM existing |

Replika identik di level `grade` (1.566.065 baris, `max(updated_at)` sama). Dashboard mayoritas (12/25) membaca warehouse; sisanya (13/25) membaca prod.

## 1. Tabel sumber penilaian (dua sistem paralel)

| Tabel | Dipakai level | Kolom kunci | Catatan |
|---|---|---|---|
| `grade` | **P3–P6, Secondary, JC** | `student_grade_id`, `updated_at`, `deleted_at` | 1.561.945 baris live. Sumber nilai utama dashboard P3–P6. |
| `learning_indicator_grade` (LIG) | **P1–P2** | `student_id`, `student_report_id`, `academic_year_id`, `mark`, `created_at` | 120.458 baris; 116.014 punya `mark`; **0 baris tanpa `student_report_id`** → LIG selalu terikat ke `student_report`. |
| `student_grade` | penghubung siswa↔mapel | `student_id` | Dipakai untuk anti-join "kelas tanpa nilai". |

Implikasi: view yang hanya membaca LIG otomatis kehilangan seluruh P3–P6. Ini bukan bug data, melainkan **perbedaan skema penilaian antar jenjang**.

## 2. Tabel laporan

| Tabel | Peran | Kolom kunci |
|---|---|---|
| `student_report` | kontainer per siswa (bukan per finalisasi). **Tidak punya kolom `status`.** | `student_id`, `class_year_id`, `src_id`, `migrated_at` |
| `report` | snapshot hasil generate. 57.159 baris. | `student_report_id`, `grade_snapshot` (JSON), `html`, `weighted_average` |

`report` **di-regenerate setiap kali grade disimpan** (`grade.service.ts:221-235` → `ReportService.create()`), tetapi lag vs `grade` tetap median 21,9 hari karena jadwal input ≠ jadwal regenerasi efektif.

`student_report` punya 1–7 baris per siswa (total 17.129 untuk ~6.942 siswa ber-class_year) → join `class_year` lewat `sr.class_year_id` membuat satu siswa muncul per tahun historis.

## 3. Tabel cohort & kalender

| Tabel | Kolom kunci |
|---|---|
| `student` | `current_class_year_id`, `deleted_at` |
| `class_year` | `academic_year_id`, `active_status` (enum `'1'`=active, `'2'`=inactive), `master_level_id`, `homeroom_teacher_id` |
| `academic_year` | `year`, `term1_start_date`, `term2_start_date`, `term3_start_date`, `term4_start_date`, `term4_end_date` |
| `master_level` | `name` (Primary 1…6, Kindergarten 1/2, Nursery, Pre Nursery, Secondary, Junior College, Bridging) |
| `banding` / `banding_students_student` / `subject_year` | guru-mapel; `subject_year.class_year_id` taut ke AY |
| `attendance` | `date` (dipakai K5), `class_year_id`, `deleted_at` |

**AY aktif** = `academic_year.deleted_at IS NULL AND term1_start_date <= now() ORDER BY year DESC LIMIT 1` → saat ini id 27, 2026/2027.

## 4. Master analytic

```
analytic(
  id            integer PK,
  name          varchar,
  code          integer,        -- = id dashboard Metabase
  analytic_type enum('1','2','3'),  -- 1=AB, 2=Principal, 3=HoD
  created_at, updated_at, deleted_at,
  src_id, src_db, migrated_at
)
```

`code` bukan unik lintas `analytic_type` **secara sengaja** — dashboard yang sama (mis. `2`) ditampilkan untuk tiga portal. Unik **per** type (18/23/19).

## 5. View analitik (27 total)

```
view_cca_grade                    view_leaps_remarks               view_progress_awards
view_count_student_access_primary view_lo_analytics                view_sb_score
view_ebadge_summary               view_lo_certificate              view_student_attendance_list
view_ftp_grade                    view_lo_grade                    view_student_attendance_report
view_name                         view_lo_mark_award               view_student_parent
view_p3_6_mark                    view_lo_mark_summary             view_subject_class_count
view_p3_mark                      view_pickup_release              view_subject_level_student_number
view_primary_awardees             view_sve_item_analysis           view_sve_item_analysis_campus
view_sve_item_analysis_classroom  view_sve_printing_labels         view_total_students
```

Ketergantungan (dari `_view_report_deps.py`):

| Kelompok | Baca `report` final | Pakai `student_report` | Pakai LIG |
|---|---|---|---|
| `view_lo_*` (analytics, grade, mark_summary, certificate, mark_award) | tidak | ya | ya |
| `view_ebadge_summary`, `view_cca_grade`, `view_ftp_grade`, `view_leaps_remarks`, `view_primary_awardees` | tidak | ya | tidak/mixed |
| `view_name`, `view_p3_6_mark`, `view_progress_awards`, `view_sb_score` | **ya** | ya | tidak |
| `view_sve_item_analysis*`, `view_student_attendance_*`, `view_total_students`, `view_subject_*` | tidak | tidak | tidak |

**Tidak ada materialized view** (`pg_matviews` kosong).

**Penting**: dari 27 view di atas, hanya **5** yang benar-benar direferensikan kartu dashboard: `view_lo_grade` (dash 9), `view_p3_6_mark` (dash 10), `view_ebadge_summary` (dash 28), `view_primary_awardees` (dash 27), `view_progress_award_*` (dash 41). `view_lo_analytics` — yang dipakai analisis awal — **tidak dipakai kartu mana pun**. Lihat `dashboard-inventory.md`.

## 5a. Tabel precompute warehouse (`aisb_*`)

Per tahun akademik (`_27` = AY 2026/2027), di DB BBS Analytics (id 2):

| Tabel | Grain | Kolom kunci | Cakupan |
|---|---|---|---|
| `aisb_grade_cat` | siswa × subject × component | `student`, `uid`, `programme`, `level`, `subject`, `component`, `score`, `academic_year` | **Primary saja**, 1.504 siswa AY27 |
| `aisb_grade_cat_level` | level × subject | agregasi per level | Primary |
| `aisb_grade_cat_class` | classroom × subject | agregat per kelas | Primary |
| `aisb_grade_cat_s` / `_level_s` / `_class_s` | varian weighted/`-s` | weighted score | Primary |

Programme terisi 7 campus: PIK Primary (551), Kebon Jeruk (252), Semarang (225), Bandung (212), Malang (145), Balikpapan (116), PIK Test (3). Level P1–P6: 278/258/246/228/237/257. **Secondary, Kindergarten, JC tidak ada.**

## 6. Bentuk `view_lo_analytics` (ringkas)

```
WITH raw AS (
  SELECT s.id, s.name AS student_name, sr.class_year_id, ...
  FROM student_report sr
  JOIN student s ON ...            -- hanya siswa punya student_report
  JOIN class_year cy ON cy.id = sr.class_year_id
  JOIN ... banding / banding_students_student / subject_year / classroom / homeroom
  JOIN learning_indicator_grade lig ON lig.student_report_id = sr.id
  WHERE lig.mark IS NOT NULL       -- <- filter populasi terbesar
)
SELECT ... academic_year, subject, avg(mark) ...
```

Filter/join yang memotong populasi, berurutan dampaknya (AY 2026/2027):
1. `student_report` → −214 (1.773 → 1.559)
2. `learning_indicator_grade` + `mark IS NOT NULL` → **−1.017 (1.559 → 542)** ← dominan
3. `banding` → irisan 0 tambahan
4. join akhir (`subject_year`/`classroom`/homeroom) → −1 (542 → **541**)

## 7. Kandidat index (belum dibuat; ukur sebelum apply)

```sql
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_grade_updated_at
  ON grade (updated_at) WHERE deleted_at IS NULL;            -- K1, K2
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_lig_ay_student
  ON learning_indicator_grade (academic_year_id, student_id) WHERE deleted_at IS NULL;  -- coverage, K4
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_sr_student
  ON student_report (student_id) WHERE deleted_at IS NULL;   -- join & coverage
CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_cy_ay_active
  ON class_year (academic_year_id, active_status) WHERE deleted_at IS NULL; -- K3, cohort
```

Jangan apply di v1 tanpa bukti `EXPLAIN (ANALYZE)` pada endpoint yang sudah jalan; p50 saat ini 1,06 s tanpa index baru.

## 8. Kandidat perbaikan v2

**A. Cakupan jenjang (P-A):** perluas job ETL precompute `aisb_*` agar mencakup Secondary/JC (dan tentukan apakah TK ikut). Alternatif sementara: empty-state per jenjang (FR-16).

**B. View gabungan (P-B):** `view_cohort_coverage` — menyatukan LIG + grade per level.

## 8a. Kandidat view v2

`view_cohort_coverage` — menyatukan LIG + grade per level sehingga P3–P6 tidak hilang:

```
cohort (student × class_year × master_level)
LEFT JOIN LIG (P1–P2)  → nilai LO
LEFT JOIN grade (P3–P6) → nilai mapel
→ kolom: student_id, level, has_lig, has_grade, covered_bool
```

Butuh keputusan semantik OQ-AR-07 sebelum ditulis. **Bukan bagian v1.**
