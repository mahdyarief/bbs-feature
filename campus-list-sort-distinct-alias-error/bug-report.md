---
title: Campus list — sort kolom Branch menghasilkan "column distinctAlias.Campus_branch_id does not exist"
status: open
severity: major
product: BBS LMS
portal: Admin
author: System Analyst
date: 2026-12-02
verified_with: code review (backend + frontend), reproduksi logis dari source TypeORM
---

# Campus list — sort kolom Branch error `distinctAlias.Campus_branch_id does not exist`

## Summary

Di admin portal, halaman **Campus** gagal memuat data saat user mengurutkan (klik header) tabel setelah berpindah halaman. Setiap percobaan memunculkan toast merah berulang:

```
column distinctAlias.Campus_branch_id does not exist
```

Kolom yang diklik di laporan: header **Branch**. Gejala persis seperti laporan:

> masuk campus → klik page 2,3,4,5,6 dst → lalu klik salah satu field header table dari data campus

**Penyebab: `selectsObj` dari frontend tidak menyertakan `branchId`, sementara sort mengirim `sortBy=branchId`.** Saat ada `take/skip` (pagination) dan query hasilnya di-`distinct`, TypeORM menjalankan dua langkah: subquery `distinctAlias` yang hanya men-select kolom terpilih plus `ORDER BY`, lalu query utama berdasarkan id. `ORDER BY Campus_branch_id` tetap muncul walau kolom itu tidak ada di `SELECT`, sehingga PostgreSQL menolak dengan `column ... does not exist`.

---

## Steps to Reproduce

1. Login admin, buka **School Master Data → Campus** (`/campuses`).
2. Pindah ke halaman 2, lalu 3, 4, 5, 6 (pagination aktif, `take/skip` terisi).
3. Klik header kolom **Branch** untuk sort ascending.
4. Perhatikan toast error dan tabel gagal refresh.

**Actual Result:** HTTP 500, toast `column distinctAlias.Campus_branch_id does not exist`.
**Expected Result:** Tabel terurut berdasarkan nama Branch, tanpa error.

Catatan: langkah "pindah halaman dulu" penting karena `take/skip` memicu jalur distinct-pagination TypeORM. Di halaman 1 dengan perilaku yang sama, sort juga akan gagal; urutan langkah di laporan hanya cara user menemukannya.

---

## Root Cause

### 1. Frontend tidak men-select `branchId`

```jsx
// bbs/client/src/views/campuses/Campuses.jsx:115-130
query={{
  selectsObj: JSON.stringify({
    name: true,
    code: true,
    location: true,
    branch: { id: true, name: true },   // branchId TIDAK ada
    programmes: { id: true, name: true }
  }),
  relationsObj: JSON.stringify({
    branch: true,
    programmes: true
  })
}}
```

Kolom yang diklik adalah `key: "branchId"`:

```jsx
// bbs/client/src/views/campuses/Campuses.jsx:73-82
{
  key: "branchId",
  title: "Branch",
  reducerName: "branches",
  singularName: "branch",
  ...
}
```

Data-table membentuk `sortBy` dari `sortKey ?? key`:

```jsx
// bbs/client/src/components/data-table/hooks/useUpdateColumnSetting.jsx:157-164
const sortKey = sortedColumns?.sortKey ?? sortedColumns?.key;
queryCallback({ ...queryStr, sortBy: isAsc ? sortKey : "-" + sortKey });
```

Karena kolom tidak punya `sortKey`, yang dikirim adalah `sortBy=branchId`. Backend memetakan ini ke `Campus.branchId` → kolom DB `branch_id`:

```ts
// api_nest/src/helpers/dynamic-qb.ts:149-161
const sort = !_.isEmpty(options.sortBy) ? sortAttributeHelper(options.sortBy) : null;
if (sort) {
  const sortKey = Object.keys(sort)[0];           // "branchId"
  qb.addOrderBy(rootAlias + '.' + sortKey, sortValue);  // "Campus.branchId"
}
```

### 2. `DynamicQueryBuilder` men-select kolom secara eksplisit

```ts
// api_nest/src/helpers/dynamic-qb.ts:39-60
const columnSelected: string[] = [`${rootAlias}.id`, `${rootAlias}.createdAt`];
const select = options.selectsObj;
if (!_.isEmpty(select)) { ... columnSelected.push(`${alias}.${select}`); }
qb.select(_.uniq(columnSelected));   // hanya kolom di selectsObj
```

`Campus.branch_id` **tidak** masuk `columnSelected`, tetapi dipakai di `ORDER BY`.

### 3. `take` + `skip` memaksa TypeORM memakai `distinctAlias`

```ts
// api_nest/src/helpers/dynamic-qb.ts:163-176
const take = options.pageSize ?? 5;
const skip = (options.page ?? 0) * take;
qb.take(take);
qb.skip(skip);
return await qb.getManyAndCount();
```

TypeORM `^0.3.10` menghasilkan pola:

```sql
-- Langkah 1 (id subquery)
SELECT DISTINCT "distinctAlias"."Campus_id" AS "ids_Campus_id"
FROM (SELECT ... "Campus"."branch_id" AS "Campus_branch_id" ... ) "distinctAlias"
ORDER BY "distinctAlias"."Campus_branch_id" ASC   -- <-- kolom bukan di SELECT => error
LIMIT 10 OFFSET 10;
```

Inilah asal nama `distinctAlias.Campus_branch_id`.

### 4. Kenapa kasus ini tidak konsisten dengan sort lain

Beberapa kolom lain kebetulan berhasil karena kolomnya ikut ter-select, atau karena tidak memicu bentuk query yang sama:

| Kolom yang di-sort | Nilai `sortBy` | Ada di `selectsObj`? | Hasil |
|---|---|---|---|
| **Branch** | `branchId` | **tidak** (ada `branch` relasi) | **gagal** |
| Name | `name` | ya | ok |
| Code | `code` | ya | ok |
| Location | `location` | ya | ok |
| Campus Programme | `programmesIds` | tidak | perlu dicek, kemungkinan gagal juga |

Ini memperkuat bahwa masalahnya select-list vs order-by, bukan sekadar kolom Branch.

---

## Affected Components

| Layer | File | Impact |
|-------|------|--------|
| Frontend | `bbs/client/src/views/campuses/Campuses.jsx:73-82` | Kolom `branchId` dipakai untuk sort |
| Frontend | `bbs/client/src/views/campuses/Campuses.jsx:115-130` | `selectsObj` tidak memuat `branchId` |
| Backend | `api_nest/src/helpers/dynamic-qb.ts:39-60` | Column select-list dibangun eksklusif dari `selectsObj` |
| Backend | `api_nest/src/helpers/dynamic-qb.ts:149-161` | `addOrderBy` tidak memverifikasi kolom ikut ter-select |
| Backend | `api_nest/src/helpers/dynamic-qb.ts:163-176` | `take/skip` memicu jalur distinct-pagination |

**Scope lebih luas:** `DynamicQueryBuilder` dipakai banyak modul yang memakai `findWithQuery`. Modul mana pun yang (a) memakai `take/skip`, (b) punya kolom sort yang tidak ada di `selectsObj`, dan (c) query-nya menghasilkan distinct akan terkena error yang sama. Perlu audit pemakaian `findWithQuery` di modul lain.

---

## Proposed Solution

### Opsi A (fast fix, terbatas pada Campus)

Tambahkan `branchId: true` ke `selectsObj` di `Campuses.jsx`:

```jsx
selectsObj: JSON.stringify({
  name: true,
  code: true,
  location: true,
  branchId: true,
  branch: { id: true, name: true },
  programmes: { id: true, name: true }
}),
```

Cepat dan aman untuk halaman ini, tetapi tidak menyelesaikan akar masalah di helper.

### Opsi B (recommended, perbaikan sistemik di `DynamicQueryBuilder`)

Sebelum `addOrderBy`, pastikan kolom yang dipakai untuk sort ikut masuk select-list atau auto-join relasi yang benar:

```ts
// dynamic-qb.ts, sebelum addOrderBy
const entityColumn = this.entityMeta.findColumnWithPropertyPath(sortKey);
if (entityColumn && !columnSelected.includes(`${rootAlias}.${sortKey}`)) {
  columnSelected.push(`${rootAlias}.${entityColumn.propertyPath}`);
  qb.addSelect(`${rootAlias}.${entityColumn.propertyPath}`);
}
```

Ini melindungi semua modul pemakai `findWithQuery` sekaligus, dan meniru pendekatan yang sudah dipakai di `cca-year.service.ts:334-350` (re-assert relation yang dibutuhkan sort).

### Opsi C (validasi + fallback)

Bila `sortKey` bukan kolom maupun relasi yang sah, abaikan sort dan pakai default order, alih-alih meneruskan ke TypeORM. Ini sekaligus menutup pola 500 dari `features/list-sortby-invalid-500`.

### Catatan keputusan

- Opsi A menyelesaikan keluhan user sekarang; Opsi B sebaiknya tetap dilakukan karena bug ini generik.
- Bila kolom Branch memang diinginkan terurut berdasarkan **nama branch** (bukan `branch_id`), maka solusinya berbeda: kirim `sortBy=branch.name` dan pastikan alias `branch` ter-join. Ini perlu keputusan Product: sort Branch berdasarkan id, atau berdasarkan nama?

---

## Notes

- Tidak ada perubahan kode. Isi adalah hasil pembacaan `Campuses.jsx`, `dynamic-qb.ts`, `find-options-helper.ts`, `utils.helper.ts` (`sortAttributeHelper`), dan entity `Campus`.
- `branchId` adalah kolom nyata (`@Column({ name: 'branch_id' })`), jadi error bukan karena kolom tidak ada di tabel — melainkan karena kolom tidak ada di **select-list** query yang dihasilkan.
- Pola bug yang sama pernah ditangani di `cca-year.service.ts:334-350` dengan komentar eksplisit soal `distinctAlias`; helper `DynamicQueryBuilder` belum mendapat perbaikan yang setara.
- Terkait tapi berbeda: `features/list-sortby-invalid-500` (sortBy ngawur → 500, seharusnya 400). Brief ini soal `sortBy` sah yang gagal karena tidak ter-select.
- Belum ada recording Jam; silakan isi Test Identity saat verifikasi di staging.
