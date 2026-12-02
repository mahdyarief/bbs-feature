---
title: Teacher portal conduct/learning-outcome halaman load lama, request abort ~6 detik
status: open
severity: major
product: BBS LMS
portal: Teacher
author: Ariel Wirawan Saputra
date: 2026-12-02
jam: https://jam.dev/c/33675cd6-8a72-4cc0-b85b-bf8eef00ca93
---

# Teacher portal halaman conduct/learning-outcome load lama dan request abort ~6 detik

## Summary

Saat guru membuka halaman conduct / learning outcome di teacher portal (`https://teacher.smartbag.binabangsaschool.com/conduct/100947/27?academicYearId=27&pageSize=8&page=0`), beberapa request API macet sekitar 4–6 detik lalu abort/failed to fetch, sehingga halaman terasa sangat lama untuk load.

Bug ini terjadi pada beberapa endpoint sekaligus, bukan satu endpoint saja, pola yang mengarah pada backend yang mengambil data tanpa batasan (tanpa pagination/LIMIT) sehingga melakukan full table scan pada tabel yang sudah besar di produksi.

**Ekspektasi:** halaman conduct/learning outcome load cepat, response API kembali dalam waktu singkat, dan tidak ada request yang abort karena timeout.

---

## Test Identity / Akun Akses

| Field | Nilai |
|-------|-------|
| Reporter / Tester | Ariel Wirawan Saputra |
| Email (Jam account) | (tidak tercantum di Jam) |
| Jam author ID | a91848ae-261f-4f41-aa59-c6c397fff39f |
| User ID (dari console log) | (tidak ditemukan di console log yang tersedia) |
| Portal URL | https://teacher.smartbag.binabangsaschool.com/conduct/100947/27 |
| Environment API | https://api.binabangsaschool.dev |
| Data konteks (class ID / daId / tanggal) | classYearId=100947, academicYearId=27, term=2 |
| Browser / OS | Chrome 154.0.8037.58, macOS 26.3.0 (arm) |

---

## Steps to Reproduce

1. Login ke teacher portal sebagai guru.
2. Buka halaman conduct: `https://teacher.smartbag.binabangsaschool.com/conduct/100947/27?academicYearId=27&pageSize=8&page=0`.
3. Pilih Term 2.
4. Amati request ke `GET /api/v1/conducts/` dan `GET /api/v2/subjectYears/` — request ini menunggu sekitar 4–6 detik lalu abort (`chromium_net_error: Failed to fetch`) atau kembali dengan status kosong.

**Actual Result:** Beberapa GET request abort / gagal fetch setelah menunggu beberapa detik; halaman load sangat lama.

**Expected Result:** Semua GET request kembali dalam waktu cepat dan halaman render tanpa menunggu berdetik-detik.

---

## Root Cause Analysis

### Bug #1 — `pageSize=0` menyebabkan `take: 0` → tanpa LIMIT → full table scan — `api_nest/src/common/dto/page-options.dto.ts` (line 46-54) dan `api_nest/src/helpers/find-options-helper.ts` (line 48-53)

Dari rekaman Jam, frontend mengirim `pageSize=0` ke beberapa endpoint (mis. `GET /api/v1/conducts/?pageSize=0`). Di backend, `PageOptionsDto.pageSize` divalidasi dengan `@Min(0)`, sehingga nilai `0` dianggap valid dan tidak ditolak.

Selanjutnya di `findOptionsHelper`, kondisi pagination diterapkan saat `page` dan `pageSize` defined:

```typescript
// api_nest/src/helpers/find-options-helper.ts:48-53
...(options.page !== undefined && options.pageSize !== undefined
  ? {
      take: options.pageSize,      // take: 0
      skip: options.page * options.pageSize,  // skip: 0
    }
  : {}),
```

Di TypeORM, `take: 0` berarti **tanpa klausul LIMIT**, jadi query mengembalikan **semua baris** dari tabel (mis. semua conduct / subject-year) tanpa pagination. Pada tabel produksi yang sudah besar, ini berarti full table scan yang berat — cocok dengan pola ~4–6 detik dan abort yang tercatat di Jam.

**Faktor pendukung:**
- `PageOptionsDto.pageSize` default adalah 5, dan validasi `@Min(0)` mengizinkan `0` (`api_nest/src/common/dto/page-options.dto.ts:46-54`).

---

## Bukti dari Jam (https://jam.dev/c/33675cd6-8a72-4cc0-b85b-bf8eef00ca93)

| Sumber | Temuan |
|--------|--------|
| **Video (t=0:00–0:09)** | Halaman conduct dibuka, klik Term 2, lalu reload halaman beberapa kali; beberapa request macet lalu gagal. |
| **Network** | `OPTIONS /api/v1/conducts/` ×5 (terakhir [0:09 #357]), `GET /api/v1/conducts/` ×5 (terakhir [0:09 #356]) dengan status kosong/abort; `GET /api/v2/subjectYears/` [0:05 #323] kembali 200 setelah menunggu; `GET /api/v1/programmes/10` [0:00 #17] ×4 terakhir [0:12 #399] status kosong; beberapa GET di t=0:05 berstatus `chromium_net_error: Failed to fetch`. |
| **Console** | Error: `Failed to fetch` pada beberapa request (terjadi sekitar t=0:05 saat reload). |
| **User events** | Klik `<span>Term 2</span>` [0:03 #233 dan 0:09 #354], navigasi ulang ke `/conduct/100947/27` berkali-kali. |

---

## Affected Components

| Layer | File | Impact |
|-------|------|--------|
| Backend DTO | `api_nest/src/common/dto/page-options.dto.ts:46-54` | `pageSize` divalidasi `@Min(0)`, mengizinkan nilai `0` |
| Backend Helper | `api_nest/src/helpers/find-options-helper.ts:48-53` | `take: 0` diterapkan → tidak ada LIMIT → full table scan |
| Backend Service | `api_nest/src/modules/conduct/conduct.service.ts` | Endpoint conduct menerima `pageSize=0` tanpa penolakan |
| Backend Service | `api_nest/src/modules/class-year/class-year.service.ts` | Endpoint subjectYears menerima `pageSize=0` tanpa penolakan |
| Frontend | `bbs/client` (halaman conduct/teacher portal) | Mengirim `pageSize=0` ke beberapa endpoint sekaligus |

---

## Notes

- Tidak ada perubahan kode. Seluruh isi adalah hasil pembacaan codebase dan analisis data Jam.
- Perlu verifikasi apakah `pageSize=0` berasal dari default frontend yang salah, atau parameter yang tidak dibersihkan sebelum dikirim ke API.
- Masalah ini terpadu pada beberapa endpoint (conducts, subjectYears, dan kemungkinan endpoint lain yang memakai `findOptionsHelper` dengan `pageSize=0`).
