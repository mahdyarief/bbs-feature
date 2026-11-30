---
title: Kode Learning Outcome PAL P2 tidak memuat angka level (PAL.4, seharusnya PAL2.4)
status: open
severity: minor
product: BBS LMS
portal: Teacher (gradebook & report)
author: System Analyst
date: 2026-11-30
reporter: Chanel Baker (Primary PIK)
verified_with: production DB query, 2026-11-30
---

# Kode Learning Outcome PAL P2 tidak memuat angka level

## Summary

Chanel Baker (Primary PIK) melaporkan bahwa kode PAL untuk P2 kehilangan angka level di depan titik. Contoh yang muncul: `.4`, padahal yang diharapkan `2.4` (atau `PAL2.4`).

Laporan awal:

> In Smartbag, PAL for P2 is missing the number 2 before the point (.). It just says .4 for example. I see this is the case for Term 1 and 2. Term 1 had no issue last term.

**Penyebab: nilai `code` pada Learning Outcome PAL P2 tersimpan sebagai `PAL`, bukan `PAL2`.** Kode indikator kemudian dibentuk dari `code` + urutan, sehingga menghasilkan `PAL.1`, `PAL.2`, `PAL.3`, `PAL.4`. Angka level tidak pernah ada di data, jadi tidak ada yang "hilang" saat render — memang tidak pernah tersimpan.

---

## Bukti dari data produksi

### 1. Kode LO PAL P1 dan P2 identik

```sql
SELECT id, code, subject_id, master_level_id, created_at, updated_at
FROM learning_outcome WHERE subject_id IN (844, 845) ORDER BY id;
```

| id | code | subject_id | master_level_id | created_at | updated_at |
|---|---|---|---|---|---|
| 26 | PAL | 844 | 1 | 2024-08-14 07:54:27 | 2026-11-26 06:40:57 |
| 27 | PAL | 845 | 2 | 2024-08-14 07:54:45 | 2026-11-26 06:58:18 |

Subject 844 = PAL P1, subject 845 = PAL P2. Keduanya memakai `code = 'PAL'`. Akibatnya kode indikator P1 dan P2 sama-sama `PAL.1` sampai `PAL.6`, tidak bisa dibedakan.

### 2. Indikator mengikuti kode induk

```sql
SELECT id, code, "order", created_at, updated_at
FROM learning_indicator WHERE learning_outcome_id IN (26, 27) ORDER BY learning_outcome_id, "order";
```

| learning_outcome_id | code | order |
|---|---|---|
| 26 (P1) | PAL.1 … PAL.6 | 1 … 6 |
| 27 (P2) | PAL.1 … PAL.6 | 1 … 6 |

Dua belas indikator, dan enam di antaranya duplikat kode dengan P1.

### 3. Perbandingan dengan subject P2 lain

```sql
SELECT s.initials, lo.code
FROM learning_outcome lo JOIN subject s ON s.id = lo.subject_id
WHERE lo.master_level_id = 2 AND lo.deleted_at IS NULL ORDER BY s.initials;
```

| Subject | Initials | LO code P2 | Sesuai pola |
|---|---|---|---|
| Art & Crafts | ART | AR2 | ya |
| Bahasa Indonesia | BI | BI2 | ya |
| Character First | CF | CF2 | ya |
| Chinese Language (Level 1) | CL | CL.L1 2 | ya |
| Chinese Language (Level 2) | CL | CL.L2 2 | ya |
| English Language | EL | EL2 | ya |
| Indonesian Studies | IS | IS2 | ya |
| Mathematics | MAT | MAT2 | ya |
| Physical Education | PE | PE2 | ya |
| PPKn | PPKn | PPKn2 | ya |
| Science | SCI | SC2 | ya |
| **Faith Builder** | FB | **FB** | **tidak** |
| **Music** | MUS | **MUS** | **tidak** |
| **PAL - Play and Learn** | PAL | **PAL** | **tidak** |

**Temuan tambahan: bukan hanya PAL.** Faith Builder dan Music juga tidak memuat angka level. Jadi ini pola yang lebih luas, bukan kasus tunggal PAL.

### 4. Kenapa Term 1 dan Term 2 sama-sama kena

Learning Outcome tidak disimpan per term. Yang per term adalah `learning_outcome_year`. LO PAL P2 (`id = 27`) dipakai ulang di Term 1, 2, 3, dan 4:

```sql
SELECT id, campus_id, academic_year_id, master_level_id, term, base_learning_outcome_year_id
FROM learning_outcome_year WHERE master_level_id = 2 AND deleted_at IS NULL;
```

Baris dengan `term = 1` (id 2734 dan turunan campus-nya) dan `term = 2` (id 2736 dan turunannya) semuanya mengacu ke basis yang sama. Karena kode salah ada di LO induk, semua term ikut salah. Ini menjelaskan kenapa Chanel melihat masalah di Term 1 dan 2 sekaligus.

Kalimat "Term 1 had no issue last term" mengindikasikan kode pernah benar di tahun ajaran sebelumnya, atau yang dimaksud adalah Term 1 tahun lalu berbeda dari Term 1 tahun ini. Perlu dicek riwayat: `updated_at` LO PAL P2 adalah **2026-11-26 06:58:18**, artinya record ini disentuh baru-baru ini.

---

## Root Cause

### `learning-outcome.service.ts:69` mengisi `code` dengan `subject.initials`

```ts
// api_nest/src/modules/learning-outcome/learning-outcome.service.ts:55-85
if (options.subjectId) {
  const subject = await Subject.findOne({ where: { id: options.subjectId } });
  if (!subject) NoSubjectFoundError();
  ...
  learningOutcome.subject = subject;
  learningOutcome.code = subject.initials;   // <-- 'PAL', bukan 'PAL2'
  learningOutcome.masterLevel = masterLevel;
}

if (options.code) {
  learningOutcome.code = options.code;       // hanya menimpa bila code dikirim eksplisit
} else if (!learningOutcome.code) {
  ...
  learningOutcome.code = subject.initials;
}
```

`code` diisi dari `subject.initials` mentah, tanpa angka level. Angka level hanya masuk kalau admin mengetiknya manual lewat field `code` saat membuat LO. Subject yang dibuat melalui alur ini tanpa pengisian manual akan menghasilkan kode tanpa level.

Ini juga menjelaskan kenapa `CL.L1 2` dan `CL.L2 2` punya spasi lalu `2` — hasil input manual, bukan hasil generator. Ada dua jalur pembentukan kode yang tidak konsisten: manual dan otomatis, dan yang otomatis tidak menyertakan level.

---

## Affected Components

| Layer | File | Impact |
|-------|------|--------|
| Backend | `api_nest/src/modules/learning-outcome/learning-outcome.service.ts:69` | `code = subject.initials` tanpa angka level |
| Backend | `api_nest/src/modules/learning-outcome/learning-outcome.service.ts:84` | Fallback yang sama di jalur kedua |
| Backend | `api_nest/src/modules/learning-outcome/learning-outcome.service.ts:186` | Jalur ketiga, pola identik |
| Data | `learning_outcome.id = 27` (PAL P2) | `code = 'PAL'`, perlu dikoreksi |
| Data | `learning_outcome.id` untuk FB dan MUS P2 | `code = 'FB'`, `'MUS'`, perlu dicek apakah disengaja |

Kode indikator dibentuk dari LO code + `order`, jadi perbaikan di level LO otomatis memperbaiki semua indikator turunannya. Tidak perlu mengubah `learning_indicator`.

---

## Proposed Solution

### Opsi A (minimal, untuk kasus ini): koreksi data

```sql
-- PAL P2
UPDATE learning_outcome SET code = 'PAL2' WHERE id = 27;
```

Indikator turunan perlu disesuaikan juga bila `code`-nya disimpan sebagai string statis (bukan dihitung saat render):

```sql
UPDATE learning_indicator
SET code = 'PAL2.' || "order"
WHERE learning_outcome_id = 27;
```

Perlu dikonfirmasi dulu apakah `learning_indicator.code` dihitung saat runtime atau disimpan. Kalau disimpan, update di atas wajib. Kalau dihitung, cukup LO.

### Opsi B (sistemik, recommended): perbaiki generator kode

Ubah `code = subject.initials` menjadi menyertakan level, misalnya `PAL2` untuk master level 2. Perlu keputusan format, karena data lama memakai berbagai bentuk: `EL2`, `CL.L1 2`, `SC2`, `PPKn2`. Menyeragamkan akan memicu kebutuhan migrasi data lama.

### Opsi C: validasi saat pembuatan LO

Tolak atau beri peringatan bila `code` tidak memuat angka level, supaya tidak ada LO baru yang kembali bermasalah.

### Perlu keputusan Product/Academic

1. Format baku kode LO: `PAL2` atau `PAL 2` atau tetap `PAL` dengan level ditampilkan terpisah?
2. Apakah FB dan MUS memang sengaja tanpa angka level? Kalau tidak, keduanya kena masalah yang sama dan harus masuk scope.
3. Apakah kode yang sudah ada di laporan lama perlu diubah (retroaktif), atau hanya tahun ajaran berjalan?

---

## Notes

- Laporan menyebut `.4` dan `2.3`. Berdasarkan data, kode PAL P2 berbentuk `PAL.4`, jadi yang dilihat guru adalah bagian setelah `PAL` yang tampak terpotong. Tidak ada fungsi yang memotong string; angkanya memang tidak ada di data.
- Tidak ada perubahan kode. Seluruh isi adalah hasil pembacaan codebase dan query produksi.
- Belum ada recording Jam; kolom Test Identity sengaja dibiarkan kosong untuk diisi saat verifikasi.
- Bug kedua dari laporan Chanel (nilai 0 menjadi `-` di PDF) berada di brief terpisah: `features/gradebook-pdf-zero-rendered-as-dash/bug-report.md`.
