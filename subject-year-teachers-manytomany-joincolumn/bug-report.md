---
title: Gradebook (SubjectYear) kosong saat difilter teacherId — ManyToMany join column mismatch
status: open
severity: major
product: BBS LMS
portal: Teacher
author: OpenClaude
date: 2026-11-18
jam: https://jam.dev/c/8ba9fee5-f9a1-46ed-97b6-dc605c57d064
---

# Gradebook (SubjectYear) kosong saat difilter teacherId — ManyToMany join column mismatch

## Summary

Saat teacher Devie Liana (employee_id=5550) membuka gradebook dengan filter `teacherId=5550` & `academicYearId=27` di PIK Primary (campus 3) & Kebon Jeruk Primary (campus 1) di AY 26/27, API `GET /api/v2/subjectYears` mengembalikan `200 OK` dengan data kosong (`count: 0`, `rows: []`). Padahal Devie mengajar Music (Choir) non-academic di kedua campus tersebut.

**Ekspektasi:** API mengembalikan daftar SubjectYear yang diajar Devie (6 subject_year_ids: 102566, 102592, 102617, 102643 di campus 3; 103520, 103527 di campus 1) sesuai data di tabel `subject_year_teachers_employee`.

---

## Test Identity / Akun Akses

| Field | Nilai |
|-------|-------|
| Reporter / Tester | Ariel Wirawan Saputra |
| Email (Jam account) | arielwirawansaputra@gmail.com |
| Jam author ID | a91848ae-261f-4f41-aa59-c6c397fff39f |
| User ID (dari console log, mis. `selfUser`) | 5550 (Devie Liana) |
| Portal URL | https://admin.smartbag.binabangsaschool.com/employees |
| Environment API | https://api.binabangsaschool.dev |
| Data konteks (class ID / daId / tanggal) | teacherId=5550, academicYearId=27, campus_id=1 & 3, AY 26/27 |
| Browser / OS | Chrome 154.0.8037.58, macOS 26.3.0 |

---

## Steps to Reproduce

1. Login sebagai / impersonate Devie Liana (employee_id=5550).
2. Buka gradebook, pilih campus PIK Primary & Kebon Jeruk Primary, AY 26/27.
3. Filter `teacherId=5550`, `academicYearId=27`.
4. Panggil `GET /api/v2/subjectYears?teacherId=5550&academicYearId=27`.

**Actual Result:** API mengembalikan `200 OK` dengan `count: 0`, `rows: []` (gradebook kosong). Dalam Jam timeline #110/#314 terlihat request tersebut bernilai 200 tapi payload kosong.

**Expected Result:** API mengembalikan SubjectYear yang diajar Devie (6 baris) sesuai `subject_year_teachers_employee`.

---

## Root Cause Analysis

### Bug #1 — ManyToMany `teachers` join column name mismatch — `subject-year.entity.ts` (lines 101-102)

Entity `SubjectYear` mendefinisikan relasi `teachers` sebagai `@ManyToMany(() => Employee)` dengan `@JoinTable()` tanpa menentukan nama kolom join:

```typescript
// subject-year.entity.ts:101-102
@ManyToMany(() => Employee)
@JoinTable({ name: 'subject_year_teachers_employee' })
teachers: Employee[];
```

`@JoinTable()` tanpa `joinColumns`/`inverseJoinColumns` secara default menghasilkan nama kolom `subjectYearId` dan `employeeId`. Namun tabel asli di DB (`subject_year_teachers_employee`) menggunakan kolom `subject_year_id` dan `employee_id`.

Akibatnya, saat `findAll()` di `subject-year.v2.service.ts:192-199` membangun `whereFilters.teachers = { id: 5550 }` dan memanggil `SubjectYear.findAndCount()`, TypeORM v0.3.10 menghasilkan query yang merujuk kolom `subjectYearId` yang tidak ada:

```
QueryFailedError: column SubjectYear_SubjectYear__SubjectYear_teachers.subjectYearId does not exist
```

Terverifikasi dengan reproduce script (`/tmp/typeorm-test/repro-teachers.ts`) terhadap DB production: `findAndCount` dengan filter `teachers` throw `QueryFailedError` tepat seperti di atas.

### Diskrepansi: 200 OK bukan 400 BAD_REQUEST

Codebase ini mendaftarkan `InternalServerErrorExceptionFilter` secara global di `main.ts:60`, yang memetakan `QueryFailedError` → `400 BAD_REQUEST` (lines 97-108). Tidak ada try/catch yang menekan error di service/controller/interceptor chain. Berdasarkan kode ini, API seharusnya mengembalikan 400, bukan 200 OK empty. Hal ini menunjukkan environment yang direkam di Jam berjalan dengan **build yang berbeda** dari repo ini, atau ada lapisan upstream yang menanggulangi error sebelum mencapai filter.

**Akar masalah:** Join column name mismatch antara `@JoinTable()` default (`subjectYearId`/`employeeId`) dan skema DB (`subject_year_id`/`employee_id`).

---

## Bukti dari Jam (https://jam.dev/c/8ba9fee5-f9a1-46ed-97b6-dc605c57d064)

| Sumber | Temuan |
|--------|--------|
| **Video (t=...)** | Devie Liana membuka gradebook dengan filter campus PIK Primary & Kebon Jeruk Primary, AY 26/27 — daftar kosong |
| **Network** | `GET /api/v2/subjectYears?teacherId=5550&academicYearId=27` → `200 OK`, payload `count: 0`, `rows: []` (timeline #110/#314) |
| **Console** | Tidak ada error JS yang terlihat di frontend (error dibackend disaring sebelum sampai client) |
| **User events** | Klik filter campus + tahun ajaran, tetap menghasilkan data kosong |

---

## Affected Components

| Layer | File | Impact |
|-------|------|--------|
| Backend Entity | `src/modules/subject-year/entities/subject-year.entity.ts` (lines 101-102) | `@JoinTable()` default join column salah nama vs DB |
| Backend Service | `src/modules/subject-year/v2/subject-year.v2.service.ts` (lines 192-199) | `whereFilters.teachers = { id }` memicu QueryFailedError |
| Backend Filter | `src/filters/internal-server-error.filter.ts` (lines 97-108) | QueryFailedError → 400 (tidak terpicu karena build berbeda) |
| Frontend | `bbs/client-teacher/src/actions/makeApiRequest.js` | Menerima 200 OK kosong, tidak ada error ditampilkan |

---

## Proposed Solution Options

### Option A: Sertakan `joinColumns` & `inverseJoinColumns` secara eksplisit di `@JoinTable()` (Recommended)

Tambahkan nama kolom yang sesuai dengan skema DB di `subject-year.entity.ts`:

```typescript
@ManyToMany(() => Employee)
@JoinTable({
  name: 'subject_year_teachers_employee',
  joinColumns: [{ name: 'subject_year_id', referencedColumnName: 'id' }],
  inverseJoinColumns: [{ name: 'employee_id', referencedColumnName: 'id' }],
})
teachers: Employee[];
```

Dengan demikian TypeORM akan menghasilkan query yang merujuk `subject_year_id`/`employee_id` yang benar dan `findAndCount` dengan `where: { teachers: { id: 5550 } }` akan bekerja.

### Option B: Hindari query across ManyToMany, gunakan query builder manual

Di `subject-year.v2.service.ts`, gantikan `whereFilters.teachers = { id }` dengan query yang join langsung ke tabel `subject_year_teachers_employee` melalui QueryBuilder, sehingga tidak bergantung pada metadata relasi TypeORM.

Pilihan ini lebih banyak boilerplate dan tidak memanfaatkan relasi Entity yang sudah ada, jadi **Option A direkomendasikan**.

---

## Notes

- Tingkat sekolah: **Primary only** (PIK Primary campus 3 & Kebon Jeruk Primary campus 1). Bukan secondary / junior college.
- Reproduce script telah dijalankan terhadap DB production (`/tmp/typeorm-test/repro-teachers.ts`) — konfirmasi `QueryFailedError` saat filter `teachers` aktif.
- Data Devie Liana (employee_id=5550) sudah dikonfirmasi sebagai teacher Music (Choir) non-academic di PIK Primary & Kebon Jeruk Primary AY 26/27, dengan 6 subject_year_ids tercatat di `subject_year_teachers_employee`.
- Jam comment telah diposting (id `1d25cb24`) dan feedback telah disubmit (id `65b6e8ef`) di Jam recording.
- Masih terbuka: mengapa environment yang direkam mengembalikan 200 OK bukan 400 — perlu konfirmasi build yang di-deploy vs repo ini.
