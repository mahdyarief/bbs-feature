---
feature: Analytics Revamp
slug: analytics-revamp
status: draft
author: OpenClaude
date: 2026-12-14
---

# API Contract — Analytics Revamp

Module NestJS baru: `src/modules/analytics/` (bukan `analytic/` yang sudah ada). Base path mengikuti `VITE_APP_API_BASE_PATH` = `/api/`. Semua endpoint di bawah prefix `/v1/analytics`.

Auth: Bearer JWT user (guard standar proyek). **Campus selalu diambil dari sesi user**, tidak pernah dari request body/query (mencegah horizontal privilege escalation).

---

## GET `/v1/analytics/items`

Daftar item analytics untuk portal tertentu. Menggantikan pemanggilan list yang sekarang bocor soft-deleted.

**Query**
| Param | Tipe | Wajib | Nilai |
|---|---|---|---|
| `type` | enum | ya | `AB` \| `PRINCIPAL` \| `HOD` |

`type` dipetakan ke `AnalyticTypeEnum`: AB=1, PRINCIPAL=2, HOD=3.

**200**
```json
{
  "items": [
    { "code": 2, "name": "Student Performance Summary (By Subject)" },
    { "code": 18, "name": "Student Performance Summary (By Weighted Average)" }
  ],
  "as_of": "2026-12-14T09:12:03.112Z"
}
```

**Aturan**: hanya baris `analytic.deleted_at IS NULL` untuk `analytic_type` yang diminta; duplikat soft-deleted tidak muncul. `code` adalah id dashboard Metabase dan berupa integer (bukan string). Code yang sama boleh muncul di type berbeda — itu memang dashboard yang sama untuk portal berbeda.

**401/403** — token tidak ada / type tidak diizinkan untuk role user.

---

## GET `/v1/analytics/kpi`

Enam KPI live + coverage card. Query dirangkai server; FE tidak mengirim SQL.

**Query**
| Param | Tipe | Wajib | Catatan |
|---|---|---|---|
| `type` | enum | ya | `AB` \| `PRINCIPAL` \| `HOD` |
| `academic_year_id` | int | tidak | default = AY aktif (dihitung server) |

**200**
```json
{
  "as_of": "2026-12-14T09:12:03.112Z",
  "academic_year": { "id": 27, "label": "2026/2027" },
  "kpis": {
    "students_graded_today":      { "value": 0,     "unit": "students", "label": "Nilai hari ini" },
    "grades_entered_7d":          { "value": 1797,  "unit": "grades",   "label": "Nilai 7 hari" },
    "classes_no_entry_7d":        { "value": 155,   "unit": "classes",  "label": "Kelas tanpa input 7 hari", "caveat": "bergantung kelengkapan report" },
    "lo_assessments_7d":          { "value": 1927,  "unit": "entries",  "label": "Asesmen LO 7 hari" },
    "attendance_today":           { "value": 3,     "unit": "records",  "label": "Kehadiran hari ini" },
    "reports_pending_finalization": { "value": 10329, "unit": "reports", "label": "Laporan tertunda", "caveat": "bergantung kelengkapan report" }
  },
  "coverage": {
    "total": 1773,
    "with_grade": 1044,
    "with_lig": 543,
    "in_dashboard": 1504,
    "levels_without_dashboard": ["Secondary 1-4 Express", "Kindergarten", "Junior College"],
    "students_without_dashboard": 88,
    "threshold": 95,
    "below_threshold": true
  }
}
```

**Definisi query** (validasi prod 2026-12-14, p50 total 1.061–1.141 ms):

| Key | SQL inti |
|---|---|
| `students_graded_today` | `count(DISTINCT student_grade_id) FROM grade WHERE deleted_at IS NULL AND updated_at >= date_trunc('day', now())` |
| `grades_entered_7d` | `count(*) FROM grade WHERE deleted_at IS NULL AND updated_at >= now()-interval '7 days'` |
| `classes_no_entry_7d` | CTE `current_ay` + `class_year active_status='1'` anti-join `grade` (7 hari) |
| `lo_assessments_7d` | `count(*) FROM learning_indicator_grade WHERE deleted_at IS NULL AND created_at >= now()-interval '7 days'` |
| `attendance_today` | `count(*) FROM attendance WHERE deleted_at IS NULL AND date = CURRENT_DATE` |
| `reports_pending_finalization` | `count(*) FROM student_report sr WHERE deleted_at IS NULL AND NOT EXISTS (report r WHERE r.student_report_id=sr.id)` |
| `coverage.with_grade` | siswa cohort ∧ punya `grade` |
| `coverage.with_lig` | siswa cohort ∧ punya `learning_indicator_grade` di AY aktif |
| `coverage.in_dashboard` | `DISTINCT student` di `aisb_grade_cat_<AY>` (warehouse DB) |
| `coverage.students_without_dashboard` | siswa cohort di level yang tidak ada di precompute |

**Catatan arsitektur**: `kpis` dibaca dari **DB prod** (id 3); `coverage.in_dashboard` dibaca dari **warehouse** (id 2). Bila backend hanya punya satu koneksi, coverage dashboard harus dihitung lewat query cross-database atau di-cache dari job; lihat `notes.md` OQ-AR-01.

**Errors**
| Status | Kapan | Body |
|---|---|---|
| 400 | `type` invalid | `{ "error": "INVALID_TYPE" }` |
| 401 | token invalid/expired | `{ "error": "UNAUTHENTICATED" }` |
| 500 | query gagal | `{ "error": "KPI_QUERY_FAILED", "as_of": null }` — FE render "data tidak tersedia" |

**Cache**: `Cache-Control: no-store` (KPI harus segar).

---

## GET `/v1/analytics/coverage`

Rincian siswa belum ter-cover per level **dan** cakupan dashboard per level, untuk banner FR-14. Membaca dua koneksi DB (prod + warehouse).

**Query**
| Param | Tipe | Wajib |
|---|---|---|
| `academic_year_id` | int | tidak |

**200**
```json
{
  "academic_year": { "id": 27, "label": "2026/2027" },
  "by_level": [
    { "level": "Primary 1", "cohort": 305, "in_dashboard": 278, "with_lig": 278, "with_grade": 29, "has_dashboard": true },
    { "level": "Primary 6", "cohort": 312, "in_dashboard": 257, "with_lig": 0,   "with_grade": 265, "has_dashboard": true },
    { "level": "Secondary 1-4 Express", "cohort": 34, "in_dashboard": 0, "with_lig": 0, "with_grade": 15, "has_dashboard": false },
    { "level": "Kindergarten", "cohort": 46, "in_dashboard": 0, "with_lig": 0, "with_grade": 0, "has_dashboard": false },
    { "level": "Junior College", "cohort": 8, "in_dashboard": 0, "with_lig": 0, "with_grade": 6, "has_dashboard": false }
  ],
  "uncovered_no_dashboard": 88,
  "uncovered_no_grade": 729
}
```

**Sumber `in_dashboard`**: jumlah `DISTINCT student` per `level` di `aisb_grade_cat_27` (DB warehouse id 2) untuk AY aktif. **Sumber `cohort`/`with_grade`/`with_lig`**: DB prod id 3.

Catatan penting:
- `has_dashboard = false` untuk Secondary/TK/JC adalah **temuan**, bukan bug API: precompute `aisb_*` hanya Primary. Ini yang membuat dashboard kosong untuk level tersebut.
- `with_lig = 0` untuk P3–P6 bukan bug — level itu memakai `grade`, bukan LIG.
- Endpoint ini butuh akses baca ke **dua** koneksi DB (prod + warehouse). Bila warehouse tidak terjangkau, kembalikan `in_dashboard: null` + `has_dashboard: null`, bukan gagal total.

---

## POST `/v1/analytics/embed-token`

Menandatangani JWT embed Metabase di **server**. Client tidak pernah memegang secret.

**Body**
```json
{ "dashboard_code": 2, "type": "PRINCIPAL" }
```

**Server logic**
1. Ambil `dashboard_code` (integer) dan `type`; validasi pasangan `(type, dashboard_code)` ada sebagai baris live `analytic` (`deleted_at IS NULL`) dan `type` cocok dengan role user.
2. Ambil campus dari sesi (mis. `user.campus_ids`). Bila lebih dari satu, pilih yang dikirim sebagai `campus_id` **namun tetap divalidasi milik user**; default = campus tunggal sesi.
3. Susun payload Metabase static embed (harus cocok dengan yang sekarang di-sign client, `PrincipalAnalytic.jsx:42-75`), tetapi dengan `exp`:
```json
{ "resource": { "dashboard": 2 }, "params": { "campus": [123] }, "exp": <now+300> }
```
4. Sign HS256 dengan `METABASE_EMBEDDING_SECRET` (env server).
5. Kembalikan token + URL.

**200**
```json
{
  "token": "eyJhbGciOiJIUzI1NiJ9...",
  "expires_in": 300,
  "iframe_url": "https://analytics.binabangsaschool.dev/embed/dashboard/<token>#bordered=true&titled=true"
}
```

**Errors**
| Status | Kapan |
|---|---|
| 400 | `dashboard_code` kosong / bukan angka, atau `type` invalid |
| 403 | pasangan `(type, dashboard_code)` tidak boleh untuk role user, atau campus bukan milik user |
| 404 | pasangan tidak ada / sudah soft-deleted |
| 500 | signing gagal (secret belum diset) |

**Aturan keamanan**
- TTL default 300 detik (`METABASE_EMBED_TOKEN_TTL`), tidak boleh > 300.
- `params.campus` **selalu** dari sesi; request body dengan `campus` diabaikan/ditolak.
- Respons `Cache-Control: no-store`.
- Jangan log token penuh (log `jti`/exp saja).

---

## Kompatibilitas & Rollout

- Endpoint baru berdampingan dengan flow iframe lama sampai FE migrate. Flag `VITE_ANALYTICS_V2` untuk gradual rollout.
- Setelah FE v2 stabil, hapus `VITE_APP_ANALYTIC_SECRET_KEY` dari `.env*` dan `client.config.js`, lalu rotate embedding secret di Metabase.
- `bbs/client-teacher` dan `bbs/client-student` tidak mengonsumsi endpoint ini.
