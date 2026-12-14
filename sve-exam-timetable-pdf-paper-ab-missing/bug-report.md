---
title: SVE Exam Timetable PDF — Paper 2 A/B dan Paper 4 A/B hilang huruf A/B
status: open
severity: cosmetic
product: BBS LMS
portal: Admin (client)
author: System Analyst
date: 2026-12-14
jam: https://jam.dev/c/7697404c-b7bb-43bc-bfca-375d9984cc89
---

# SVE Exam Timetable PDF — Paper 2 A/B dan Paper 4 A/B hilang huruf A/B

## Summary

Pada PDF laporan **SVE Exam Timetable** untuk **Chinese Language (Level 5)**, **Primary 5**, **AY 2026/2027**, **Exam Type FYE**, komponen ujian yang seharusnya terpisah menjadi A dan B (misal: Paper 2 A, Paper 2 B, Paper 4 A, Paper 4 B) **tampilkan huruf A/B sama sekali**.

Di database, komponen ujian tersebut benar-benar tersimpan sebagai entri terpisah (Paper 2 A dan Paper 2 B; Paper 4 A dan Paper 4 B). Namun di PDF, keduanya collapsed menjadi satu label yang sama: **"CL 2"** dan **"CL 4"**, tanpa beda huruf akhir.

**Ekspektasi:** PDF menampilkan setiap komponen dengan huruf akhir-nya, misalnya "CL 2A", "CL 2B", "CL 4A", "CL 4B", sehingga user dapat membedakan Paper 2 A dari Paper 2 B.

---

## Test Identity / Akun Akses

| Field | Nilai |
|-------|-------|
| Reporter / Tester | — |
| Email (Jam account) | — |
| Jam author ID | — |
| Portal URL | — |
| Environment API | — |
| Data konteks | Chinese Language (Level 5), Primary 5, AY 2026/2027, Exam Type FYE |
| Browser / OS | — |

---

## Steps to Reproduce

1. Buka halaman **SVE Exam Timetable** di Admin Portal
2. Pilih **Chinese Language (Level 5)**, **Primary 5**, **AY 2026/2027**, **Exam Type FYE**
3. Generate PDF laporan timetable
4. Perhatikan komponen Paper 2 dan Paper 4 — hanya tampil "CL 2" dan "CL 4" tanpa huruf A/B

**Actual Result:** PDF hanya menampilkan "CL 2" dan "CL 4", huruf A/B hilang.

**Expected Result:** PDF menampilkan "CL 2A", "CL 2B", "CL 4A", "CL 4B" (ataupun beda label untuk masing-masing komponen).

---

## Root Cause Analysis

### Bug #1 — paperName hanya mengambil 2 bagian pertama, membuang huruf A/B

**File:** `api_nest/src/modules/sve-exam-timetable-report/sve-exam-timetable-report.service.ts` (baris 271-276)

```typescript
const paperName =
  s?.componentName?.toLowerCase()?.split(' ')?.[0] === 'paper'
    ? ` ${s.componentName.split(' ')[0][0]}${
        s.componentName.split(' ')[1]
      }`
    : '';
```

`componentName` seperti `"Paper 2 A"` dipecah menjadi array `["Paper", "2", "A"]`.

Kode di atas hanya mengambil:
- index 0 huruf pertama → `"P"`
- index 1 → `"2"`

Hasil: `" P2"`. **Index 2 (`"A"` atau `"B"`) dibuang.**

Akibatnya:
- `"Paper 2 A"` → `" P2"`
- `"Paper 2 B"` → `" P2"` (sama)
- `"Paper 4 A"` → `" P4"`
- `"Paper 4 B"` → `" P4"` (sama)

Keduanya collapse jadi label identik, jadi PDF hanya mencetak satu label per nomor paper tanpa beda A/B.

---

## Bukti dari Jam

| Sumber | Temuan |
|--------|--------|
| **Video (t=...)** | User menampilkan database yang memiliki Paper 2 A/B dan Paper 4 A/B, tetapi PDF report hanya "CL 2" dan "CL 4" |
| **Network** | — |
| **Console** | — |
| **User events** | — |

---

## Affected Components

| Layer | File | Impact |
|-------|------|--------|
| Backend Service | `api_nest/src/modules/sve-exam-timetable-report/sve-exam-timetable-report.service.ts` | Baris 271-276 — logika pembuatan `paperName` membuang huruf A/B |
| Backend DTO | `api_nest/src/modules/sve-exam-timetable-report/dto/get-sve-exam-timetable-report.dto.ts` | Input parameter laporan (academicYearId, masterSveExamTypeId, masterProgrammeId) — tidak berubah |
| Backend Entity | `api_nest/src/modules/sve-exam-timetable-session/entities/sve-exam-timetable-session.entity.ts` | Entity session yang menyimpan `componentName` — data benar, tidak berubah |
| Frontend | — | PDF ditampilkan di Admin Portal — tidak ada perubahan frontend |

---

## Notes

- Ini adalah **analisis read-only saja** — tidak ada perubahan kode yang dilakukan.
- Data di database sudah benar (Paper 2 A dan Paper 2 B tersimpan terpisah); masalah ada hanya pada cara PDF menghasilkan label tampilannya.
- Referensi jam: https://jam.dev/c/7697404c-b7bb-43bc-bfca-375d9984cc89
