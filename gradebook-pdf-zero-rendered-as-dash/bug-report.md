---
title: Nilai 0 berubah menjadi "-" saat gradebook PDF di-download/print
status: open
severity: major
product: BBS LMS
portal: Teacher (gradebook LO / PAL)
author: System Analyst
date: 2026-11-30
reporter: Chanel Baker (Primary PIK)
verified_with: production DB query, 2026-11-30
---

# Nilai 0 berubah menjadi "-" saat gradebook PDF di-download/print

## Summary

Chanel Baker (Primary PIK) melaporkan bahwa nilai `0` pada HA kedua terlihat normal di layar gradebook, tetapi berubah menjadi `-` saat PDF di-download atau di-print.

Laporan awal:

> Also, in P2 Responsibility, Chen Jinhai has 0 for 2.3 (2nd HA), but when I try to download and print the pdf, it shows as -. Please advise.

**Penyebab: bug pada PDF generator.** Nilai `0` dibaca dengan kondisi truthy, sehingga dianggap "tidak ada nilai" dan ditampilkan sebagai `-`. Nilai `0` di database tersimpan dengan benar dan tidak hilang.

---

## Bukti dari data produksi

### Nilai Chen Jinhai tersimpan benar

```sql
SELECT lig.id, li.code, lig.grades, lig.average, lig.term, lig.academic_year_id, lig.subject_year_id
FROM learning_indicator_grade lig
JOIN learning_indicator li ON li.id = lig.learning_indicator_id
WHERE lig.student_id = 100508 AND li.code = 'EL2.3' AND lig.term = 2;
```

| id | code | grades | average | term | academic_year_id |
|---|---|---|---|---|---|
| 111999 | EL2.3 | `{"ha3a": 10, "ha3b": 0, "ha3c": -1}` | 11.25 | 2 | 27 |

`ha3b = 0` **ada dan bernilai nol**, bukan null dan bukan `-1`. Nilai ini yang tampil sebagai `0` di grid layar.

Catatan konteks: guru menyebut "P2 Responsibility" (nama kelas), dan kode yang dilaporkan `2.3`. Data menunjukkan kode `EL2.3` (English Language P2, indikator 3), yang cocok dengan HA kedua = `ha3b`.

### Nilai 0 memang muncul di grid layar

Grid memakai `useForm` dengan field `grades.{studentId}.{learningIndicatorId}.ha3a|ha3b|ha3c`, dan nilai `0` dirender apa adanya lewat scope slot. Perbedaan perilaku antara layar dan PDF inilah yang membuat guru menyimpulkan ada yang salah saat download.

---

## Root Cause

### 1. `getColumnValue` memakai kondisi truthy sehingga `0` dianggap kosong

```js
// client-teacher/src/views/gradebook/generateGradeBookPDF.jsx:28-46
const getColumnValue = (studentId, columnName, studentId2) => {
  if (columnName === "No" || columnName === "Student") {
    return null;
  }

  const studentGrades = grades[studentId];
  if (studentGrades?.[columnName]) {          // <-- 0 falsy, dilewati
    return studentGrades[columnName];
  }

  const studentGrades2 = grades[studentId2]?.[studentId];
  if (studentGrades2?.[columnName]) {         // <-- idem
    return studentGrades2[columnName];
  }

  const studentExtraGrades = extraGrades?.[studentId];
  if (studentExtraGrades?.[columnName]) {     // <-- idem
    return studentExtraGrades[columnName];
  }
  ...
  return null;                                // <-- jatuh ke sini untuk nilai 0
};
```

Untuk `ha3b = 0`, semua kondisi gagal karena `0` falsy, fungsi mengembalikan `null`.

### 2. `formatCellValue` mengubah `null` menjadi `-`

```js
// generateGradeBookPDF.jsx:16-26
const formatCellValue = (value) => {
  if (!value && value !== 0) {   // null -> "-"
    return "-";
  }
  return String(value);
};
```

`formatCellValue` **sudah** menangani `0` dengan benar (`value !== 0`). Jadi penyebab utama bukan di formatter, melainkan di `getColumnValue` yang lebih dulu membuang nilai `0` dan mengembalikan `null`. Kedua fungsi punya asumsi berbeda soal `0` — dan `formatCellValue` belum punya penanganan eksplisit untuk `-1`.

### 3. Semantik `-1` vs `0` — jangan tertukar

Ini penting agar perbaikan tidak salah arah. Sistem secara eksplisit membedakan keduanya:

```ts
// api_nest/src/helpers/grading/lo-average.ts:3-11
/**
 * A Learning Outcome (Primary) Holistic Assessment score of -1 represents
 * "N/A / skipped". It must be excluded from BOTH the numerator and the
 * denominator of the average. null / undefined / NaN values are ignored too.
 */
export const isValidLoScore = (score) =>
  score !== null && score !== undefined && !Number.isNaN(score) && score >= 0;
```

- **`-1` = N/A / dilewati.** Dikeluarkan dari pembilang dan penyebut rata-rata.
- **`0` = nilai sah.** Ikut dihitung sebagai nol. Ini dibuktikan oleh data: `EL2.3` Chen Term 1 `{15, 20, -1}` → rata-rata **17.5** (dua nilai valid), dan Term 2 `{10, 0, -1}` → rata-rata **11.25** (10 dan 0 keduanya dihitung, `-1` dibuang). Kalau `0` diperlakukan seperti `-1`, rata-rata Term 2 akan menjadi 10, bukan 11.25.

**Konsekuensi: nilai `0` TIDAK boleh diubah menjadi `-1`.** Mengubahnya akan mengubah rata-rata yang tersimpan dan membuat sistem menganggap HA tersebut tidak pernah dinilai. Yang salah adalah PDF yang menampilkan `-` untuk `0`, bukan datanya.

### 4. Masalah tambahan: `-1` bocor ke PDF sebagai angka

Karena `-1` truthy, `getColumnValue` mengembalikannya, lalu `formatCellValue` menampilkannya sebagai `-1` alih-alih `-`. Ini kebalikan dari bug utama dan perlu diperbaiki bersamaan: `0` harus tampil `0`, `-1` harus tampil `-`.

---

## Steps to Reproduce

1. Login sebagai teacher, buka gradebook LO untuk PAL atau English Language P2, Term 2.
2. Pastikan ada student dengan nilai `0` pada salah satu HA (contoh: Chen Jinhai, `EL2.3`, HA kedua).
3. Klik tombol download/print PDF pada gradebook tersebut.
4. Perhatikan kolom HA yang bersangkutan di PDF.

**Actual Result:** nilai `0` tampil sebagai `-`.
**Expected Result:** nilai `0` tampil sebagai `0`.

---

## Affected Components

| Layer | File | Impact |
|-------|------|--------|
| Frontend | `client-teacher/src/views/gradebook/generateGradeBookPDF.jsx:34` | `if (studentGrades?.[columnName])` membuang nilai `0` |
| Frontend | `client-teacher/src/views/gradebook/generateGradeBookPDF.jsx:39` | Idem, jalur `studentGrades2` |
| Frontend | `client-teacher/src/views/gradebook/generateGradeBookPDF.jsx:44` | Idem, jalur `extraGrades` |
| Frontend | `client-teacher/src/views/gradebook/generateGradeBookPDF.jsx:16-21` | `formatCellValue` perlu menangani `-1` → `-` secara eksplisit |
| Pemakai | `client-teacher/src/components/LOGradingTable.jsx:497-535` | `handlePrintPDF` mengirim `gradesWatch` apa adanya ke generator |

Scope: semua gradebook yang memakai `generateGradeBookPDF`, bukan hanya PAL. Nilai `0` pada kolom grade reguler, extra grade, maupun nilai akhir berisiko terkena.

---

## Proposed Solution

Ganti pengecekan truthy menjadi pengecekan keberadaan nilai (`null`/`undefined`), di ketiga jalur:

```js
const has = (v) => v !== null && v !== undefined;

if (has(studentGrades?.[columnName])) {
  return studentGrades[columnName];
}

if (has(studentGrades2?.[columnName])) {
  return studentGrades2[columnName];
}

if (has(studentExtraGrades?.[columnName])) {
  return studentExtraGrades[columnName];
}
```

Perbaiki juga formatter agar marker `-1` ditampilkan sebagai `-`, sementara nilai `0` dipertahankan:

```js
const formatCellValue = (value) => {
  if (value === -1 || value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return String(value);
};
```

Expected behavior: `0` → `"0"`; `-1`/null/undefined/NaN → `"-"`. Jangan gunakan pemeriksaan truthy untuk nilai grade.

Tidak perlu keputusan Product untuk semantik `0` dan `-1`: helper frontend/backend sudah menetapkan `0` valid dan `-1` sebagai N/A/skipped. Implementasi perlu mengikuti kontrak tersebut.

---

## Notes

- Tidak ada perubahan kode. Seluruh isi adalah hasil pembacaan codebase dan query produksi.
- Bug ini **bukan** masalah data. Nilai `0` tersimpan benar dan tampil benar di grid; hanya jalur PDF yang salah.
- **Jangan mengubah nilai `0` menjadi `-1`.** `0` adalah nilai sah yang ikut dihitung dalam rata-rata; `-1` berarti N/A/skipped dan dikeluarkan dari rata-rata. Bukti: `EL2.3` Chen Term 2 `{10, 0, -1}` → rata-rata 11.25, bukan 10.
- Ini bug terpisah dari laporan Chanel soal kode PAL P2, yang berada di brief `features/learning-outcome-code-missing-level-pal-p2/bug-report.md`.
- Belum ada recording Jam; kolom Test Identity sengaja dibiarkan kosong untuk diisi saat verifikasi.
