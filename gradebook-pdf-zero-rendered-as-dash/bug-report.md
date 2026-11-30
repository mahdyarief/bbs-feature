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

Menariknya, `formatCellValue` **sudah** menangani `0` dengan benar (`value !== 0`). Jadi bug-nya bukan di formatter, melainkan di `getColumnValue` yang sudah lebih dulu membuang nilai `0` dan mengembalikan `null`. Kedua fungsi punya asumsi berbeda soal `0`.

### 3. Kenapa `-1` tetap tampil sebagai `-` (dan itu benar)

Nilai `-1` adalah penanda "belum dinilai". Karena `-1` truthy, `getColumnValue` mengembalikannya, lalu `formatCellValue` menampilkannya sebagai `-1`. Perilaku yang diinginkan seharusnya `-`, jadi ada masalah kedua: `-1` bocor ke PDF sebagai angka. Perlu diputuskan apakah ikut diperbaiki dalam ticket ini.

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
| Frontend | `client-teacher/src/views/gradebook/generateGradeBookPDF.jsx:17` | `formatCellValue` sudah benar; jangan diubah |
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

`formatCellValue` tidak perlu diubah karena sudah menangani `0` dengan benar.

### Perlu keputusan Product

1. Apakah `-1` (belum dinilai) harus tampil sebagai `-` di PDF, bukan `-1`? Kalau ya, tambahkan penanganan eksplisit untuk `-1` di `formatCellValue` atau `getColumnValue`.
2. Apakah nilai `0` memang nilai sah yang boleh diinput guru? Kalau `0` tidak boleh diinput, sebaiknya dicegah di level form, bukan dibiarkan tersimpan lalu tampil beda antara layar dan PDF.

---

## Notes

- Tidak ada perubahan kode. Seluruh isi adalah hasil pembacaan codebase dan query produksi.
- Bug ini **bukan** masalah data. Nilai `0` tersimpan benar dan tampil benar di grid; hanya jalur PDF yang salah.
- Ini bug terpisah dari laporan Chanel soal kode PAL P2, yang berada di brief `features/learning-outcome-code-missing-level-pal-p2/bug-report.md`.
- Belum ada recording Jam; kolom Test Identity sengaja dibiarkan kosong untuk diisi saat verifikasi.
