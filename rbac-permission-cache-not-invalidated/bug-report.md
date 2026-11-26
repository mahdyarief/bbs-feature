---
title: RBAC — Role/Position yang baru di-assign tidak mengubah menu user (cache permission basi)
status: open
severity: critical
product: BBS LMS
portal: Admin
author: OpenClaude (investigasi atas laporan bu Lily)
date: 2026-11-26
jam: https://jam.dev/c/e1b1c6d0-e104-4687-9ee6-ba2ec3f9367d
---

# RBAC — Role/Position yang baru di-assign tidak mengubah menu user (cache permission basi)

## Summary

Dua staff yang menerima role atau position baru tetap melihat sidebar yang sangat terbatas. `dinii` (Administration) hanya melihat 6 dari 149 item menu, dan `janeaustria.pik` (CCA-Cordinator) hanya melihat 2 dari 149 item. Assignment role dan position sudah benar tersimpan di database, jadi akar masalahnya bukan di data assignment.

Penyebabnya tiga bug yang berada di jalur RBAC yang sama:

1. **Bug #1** — Tabel cache `user_role_extension` tidak pernah di-invalidate. Sekali row dibuat, isinya dipakai selamanya walaupun role, position, atau permission role berubah.
2. **Bug #2** — Tidak ada unique constraint `(user_id, auth_entity_type)`, sehingga request login bersamaan membuat row cache duplikat.
3. **Bug #3** — Beberapa menu dan route di FE memakai key `SUBJECT_MODULES` yang tidak terdefinisi (`CCA_YEAR`, `ANALYTIC_HOD`), sehingga menu tersebut tersembunyi untuk semua user termasuk yang punya permission-nya.

**Ekspektasi:** Setelah role/position/permission diubah, user yang terkait langsung mendapat menu sesuai hak aksesnya pada request berikutnya (paling lambat setelah refresh atau login ulang), tanpa perlu intervensi manual ke database.

---

## Test Identity / Akun Akses

| Field | Nilai |
|-------|-------|
| Reporter / Tester | bu Lily (assign role), OpenClaude (investigasi) |
| Email (Jam account) | - |
| Jam author ID | 9c11983c-624e-4198-a5ad-99e74a01f540 |
| User ID (dinii) | employee `100058`, username `dinii.kjs` |
| User ID (janeaustria) | employee `524`, username `janeaustria.pik` |
| Portal URL | Admin portal (`bbs/client`) |
| Environment API | `api_nest` (production data) |
| Data konteks | Academic Year aktif = id 27 (2026/2027) |
| Browser / OS | Chrome, Windows (dari recording Jam) |

---

## Steps to Reproduce

### Kasus A — dinii

1. Login sebagai bu Lily di Admin portal.
2. Buka Employee → cari `dinii` → assign role Administration (11), Marketing (12), Teacher (4).
3. Tambahkan position 3 (AB Admin) untuk academic year 2026/2027.
4. Login sebagai `dinii`.
5. Amati sidebar.

**Actual Result:** Sidebar hanya berisi 6 item: Student, Parents, Lesson Plan, Library, File Library, No Submission.

**Expected Result:** Sidebar mengikuti union role 2, 4, 11, 12 — sekitar 101 item dari 149 item yang ada.

### Kasus B — janeaustria.pik

1. Login sebagai admin.
2. Buat position `CCA-Cordinator` (id 26) dan set permission role-nya lewat modal "User Access Rights" — termasuk `view:CcaRegistration` dan `view:CcaRegistrationRule`.
3. Assign position tersebut ke `janeaustria.pik` untuk academic year 2026/2027.
4. Login sebagai `janeaustria.pik`, buka menu CCA.

**Actual Result:** Menu CCA Grade Settings tidak muncul. Registration Rules dan Registration Management juga tidak muncul. Sidebar total hanya 2 item.

**Expected Result:** Menu CCA Grade Settings, Registration Rules, dan Registration Management muncul sesuai permission role 26.

---

## Root Cause Analysis

### Bug #1 — Cache permission tidak pernah di-invalidate — `api_nest/src/modules/user-role/user-role-extension.service.ts` (line 18-28)

`ensureUserRoleExtension()` melakukan short-circuit: jika sudah ada row untuk `(userId, authEntityType)`, row itu langsung dikembalikan tanpa menghitung ulang permission.

```typescript
// user-role-extension.service.ts:18-28
export async function ensureUserRoleExtension(
  id: number,
  authEntityType: AuthEntityTypeEnum,
): Promise<UserRoleExtensionDto> {
  const isPermissionsCreated = await UserRoleExtension.findOne({
    where: { userId: id, authEntityType },
  });

  if (isPermissionsCreated) {
    return new UserRoleExtensionDto(isPermissionsCreated);   // <- tidak pernah hitung ulang
  }
```

Penulisan cache hanya terjadi di satu tempat (`user-role-extension.service.ts:209`), dan hanya bisa tercapai ketika row belum ada. Hasil grep seluruh `api_nest/src` menunjukkan `UserRoleExtension` dipakai di tiga titik baca (`modules/casl/casl-ability.factory.ts:46`, `modules/auth/auth.service.ts:996`, `modules/auth/auth.service.ts:1214`) dan satu titik tulis, tanpa ada kode yang menghapus atau memperbarui row cache.

Efeknya: `user_role_extension` berperilaku seperti tabel permanen, padahal fungsinya cache. Perubahannya tidak pernah sampai ke user.

### Bug #1b — Editor "User Access Rights" tidak menyentuh cache

Modal `bbs/client/src/views/accessRights/modals/AccessRightModal.jsx:309` menyimpan lewat `PUT user-role`. Di backend, `api_nest/src/modules/user-role/user-role.service.ts:94-134` hanya mengubah `userRole.permission`. Tidak ada invalidasi cache untuk user yang memakai role tersebut.

Ini menjelaskan laporan "right access sudah dibuat tapi akses tetap tidak muncul": permission role tersimpan benar, tetapi user pemegang role tetap memakai snapshot lama. Saat ini ada 21 role yang `updated_at > created_at`, artinya ada 21 role yang permission-nya pernah diubah setelah dibuat dan perubahannya belum tentu sampai ke pemegangnya.

Catatan tambahan: `AccessRightModal.jsx:305` membuang permission yang `subject`-nya kosong (`.filter((x) => !isEmpty(x?.subject))`). Data role 26 saat ini bersih (133 permission, semuanya punya subject), tetapi perilaku ini membuat kesalahan konfigurasi di masa depan hilang tanpa jejak.

### Bug #2 — Tidak ada unique constraint → row cache duplikat — entity `user_role_extension`

Tabel `user_role_extension` tidak punya unique index pada `(user_id, auth_entity_type)`, dan `ensureUserRoleExtension` memakai pola check-then-insert. Dua request bersamaan (misalnya login dan fetch permission) bisa sama-sama lolos pengecekan lalu sama-sama insert.

Kondisi produksi saat ini:

| Metrik | Nilai |
|---|---|
| Total row cache | 1383 |
| Distinct user | 1291 |
| User dengan row duplikat | 67 |
| Row berlebih akibat duplikasi | 87 |

Duplikasi ini membuat pembersihan manual lebih rapuh: menghapus satu row tidak cukup karena row lainnya masih menyajikan data yang sama.

### Bug #3 — Key `SUBJECT_MODULES` tidak terdefinisi — `bbs/client/src/constants.js`

`SUBJECT_MODULES` tidak memiliki key `CCA_YEAR` maupun `ANALYTIC_HOD`. Di BE keduanya ada (`types/enums/acl-module-type.ts`: `CCA_YEAR = 'CcaInYear'`), jadi string-nya sudah didefinisikan di sisi server, tetapi tidak diekspos di konstanta FE.

Di `bbs/client/src/containers/TheSidebar.jsx:69-70`, kondisi filter adalah:

```javascript
if (!nav.subject || (nav.subject && userAbility?.can(ACTION_MODULES.VIEW, nav.subject)))
```

Karena `SUBJECT_MODULES.CCA_YEAR` bernilai `undefined`, `!nav.subject` true sehingga item lolos tahap pertama, tetapi `can("view", undefined)` mengembalikan false di CASL. Hasil akhirnya item tetap dibuang. Ini berbeda dari `null`: nilai `undefined` membuat menu tidak bisa tampil untuk siapa pun.

Titik yang terdampak:

| File | Line | Dampak |
|---|---|---|
| `containers/_nav.jsx` | 463, 471, 479 | Menu Registration Rules, Registration Management, Registration Windows tidak pernah muncul |
| `containers/_nav.jsx` | 1173 | Menu HoD Analytic tidak pernah muncul |
| `routes.js` | 1622, 1632, 1642, 1652, 1662, 1672, 1682 | Rute CCA Registration Rules, Management, Windows terblokir walau user punya permission |
| `config/rbac/aclGroups/analyticAcl.js` | 35 | Checkbox "HoD Analytic" di modal RBAC selalu false |
| `views/ccaRegistrationRules/CCARegistrationRulesForm.jsx` | 288 | Tombol di form Rules tidak pernah muncul |
| `views/ccaRegistrationWindows/CCARegistrationWindows.jsx` | 60, 72 | Tombol dan rbacSubjectModule memakai subject undefined |
| `views/ccaRegistrationWindows/CCARegistrationWindowsForm.jsx` | 260 | Tombol di form Windows tidak pernah muncul |

Sebagai pembanding, `SUBJECT_MODULES.SVE_LOCK` juga tidak terdefinisi tetapi hanya dipakai di blok komentar (`_nav.jsx:841-847`), jadi tidak berdampak.

### Rantai baca-cache

Alur yang dipakai setiap request:

1. FE login lalu `POST /userRole/user/permissions` (`bbs/client/src/actions/api/userAbility.js:17`).
2. BE memanggil `ensureUserRoleExtension()`.
3. BE mengembalikan row cache apa adanya bila sudah ada (Bug #1).
4. FE menyimpan permission ke Redux (`reducers/abilityReducer.js`) dan membangun CASL Ability (`hooks/useAbility.js`).
5. `TheSidebar.jsx` memfilter 149 item menu dengan `can("view", subject)`.

Karena langkah 3 tidak pernah menghitung ulang, seluruh rangkaian di bawahnya selalu memakai snapshot lama.

---

## Bukti Data

### dinii (`employee_id = 100058`)

| Fakta | Nilai |
|---|---|
| Row cache | id `32207` dan `32208`, keduanya `auth_entity_type = 5` |
| Isi tiap row | 131 permission |
| Waktu cache dibuat | `2026-11-26 01:00:20` |
| Role langsung | 4 (Teacher), 11 (Administration), 12 (Marketing) |
| Position aktif | position 3 (AB Admin, AY 2026/2027), dibuat `2026-11-26 03:43` |
| Union permission seharusnya | 322 pasangan action+subject |
| Permission di cache | 131 pasangan |
| Permission `view` di cache | 3 (`LessonPlan`, `Parent`, `Student`) |
| Item menu lolos simulasi | 6 dari 149 |
| Item menu seharusnya | ~101 dari 149 |

Selisih waktu 2 jam 43 menit antara pembuatan cache dan pembuatan position menunjukkan cache dibuat sebelum assignment selesai.

### janeaustria.pik (`employee_id = 524`)

| Fakta | Nilai |
|---|---|
| Nama lengkap | Jane Wedwedan Austria |
| Row cache | id `31062`, `auth_entity_type = 5` |
| Isi cache | 211 permission |
| Waktu cache dibuat | `2026-09-23 02:48:59` |
| Role langsung | 4 (Teacher), 11 (Administration) |
| Position AY 2026/2027 | 18 (Discipline Team), 15 (Vice Principal), 11, 26 (CCA-Cordinator) |
| Position 26 dibuat | id `409` |
| Union permission seharusnya | 243 pasangan action+subject |
| Permission di cache | 211 pasangan |
| Item menu lolos simulasi | 2 dari 149 |

Perbandingan permission CCA antara cache dan yang seharusnya:

| Sumber | Permission CCA |
|---|---|
| Cache (31062) | `create:CcaInYear`, `delete:CcaInYear`, `read:CcaGradeSetting`, `read:CcaInYear`, `read:CcaInYearAssignment`, `read:CcaRegistration`, `read:CcaRegistrationRule`, `update:CcaInYear`, `view:CcaInYear` |
| Role 26 (seharusnya) | `read:CcaGradeSetting`, `read:CcaInYear`, `read:CcaInYearAssignment`, `read:CcaRegistration`, `read:CcaRegistrationRule`, `view:CcaRegistration`, `view:CcaRegistrationRule` |

Cache tidak memiliki satu pun permission `view` milik role 26. Karena menu CCA Grade Settings digerbangi `view:CcaGradeSetting`, menu tersebut hilang. Menu Registration Rules dan Management tetap akan hilang walaupun cache diperbaiki, karena Bug #3.

Role untuk position 26 sudah benar: `position_roles_user_role` mencatat `26 -> role 26`. Cache jane dibuat hampir dua bulan sebelum position itu dibuat.

---

## Affected Components

| Layer | File | Impact |
|-------|------|--------|
| Backend Service | `modules/user-role/user-role-extension.service.ts:18-28` | Short-circuit cache tanpa invalidasi (Bug #1) |
| Backend Service | `modules/user-role/user-role.service.ts:94-134` | Update role tidak invalidasi cache user pemegangnya (Bug #1b) |
| Backend Service | `modules/employee/...` (assignment position/role) | Tidak ada hook invalidasi cache saat assignment berubah (Bug #1) |
| Backend Entity | `user_role_extension` | Tidak ada unique constraint `(user_id, auth_entity_type)` (Bug #2) |
| Backend Service | `modules/casl/casl-ability.factory.ts:46` | Membaca cache tanpa revalidasi (Bug #1) |
| Backend Service | `modules/auth/auth.service.ts:996`, `:1214` | Membaca cache tanpa revalidasi (Bug #1) |
| Frontend | `constants.js` | Key `CCA_YEAR`, `ANALYTIC_HOD` tidak ada (Bug #3) |
| Frontend | `containers/_nav.jsx:463,471,479,1173` | Menu tersembunyi permanen (Bug #3) |
| Frontend | `routes.js:1622-1682` | Rute terblokir permanen (Bug #3) |
| Frontend | `containers/TheSidebar.jsx:69-70` | Filter tidak membedakan `undefined` dan `null` |

---

## Proposed Solution Options

### Option A: Invalidate cache saat assignment berubah (Recommended)

Hapus row cache `user_role_extension` milik user setiap kali terjadi perubahan yang mempengaruhi permission-nya, lalu biarkan `ensureUserRoleExtension` membangun ulang pada request berikutnya. Titik invalidasi minimal:

- assign/unassign role ke employee (`employee_roles_user_role`)
- assign/unassign position ke employee (`employee_position`)
- update permission sebuah role (`user_role.service.ts:94`), untuk seluruh employee pemegang role tersebut
- perubahan `position_roles_user_role`

Tambahan lain yang perlu masuk paket yang sama:

- unique constraint `(user_id, auth_entity_type)` diikuti perbaikan logika tulis menjadi upsert/transaction, agar duplikasi tidak terulang
- penambahan key `CCA_YEAR: "CcaInYear"` dan resolusi `ANALYTIC_HOD` di `constants.js`, plus penyesuaian `TheSidebar.jsx` agar `undefined` diperlakukan sebagai "hidden" secara eksplisit

Kelebihan: cache tetap ada sehingga performa baca tidak berubah, dan perilaku menjadi benar.

### Option B: Buang cache, hitung permission setiap request

Hapus ketergantungan pada `user_role_extension` dan hitung permission langsung dari role dan position setiap kali dibutuhkan.

Kelebihan: tidak ada kemungkinan data basi. Kekurangan: menambah beban query pada setiap request dan memerlukan pengukuran performa, serta menghapus alasan tabel ini ada.

### Option C: Tambahkan TTL pada cache

Berikan masa berlaku (misalnya beberapa menit) dan paksa rebuild setelah lewat.

Kelebihan: perubahan kode paling kecil. Kekurangan: user tetap melihat menu yang salah sampai TTL habis, dan tidak menyelesaikan kasus yang sudah telanjur basi.

---

## Rencana Pembersihan Data

Batasan dari pemilik pekerjaan: **hanya row milik dinii yang boleh dihapus** untuk saat ini. Jane dan 1291 user lain menunggu keputusan terpisah.

| User | Row yang dihapus | Catatan |
|---|---|---|
| dinii (`100058`) | `user_role_extension` id `32207`, `32208` | Setelah dihapus, dinii perlu refresh atau login ulang agar permission dibangun ulang |

Sebelum penghapusan dijalankan, perlu dicek ulang apakah kedua row masih ada dan masih identik.

---

## Notes

- Investigasi ini murni read-only. Tidak ada file yang diubah dan tidak ada operasi tulis ke database.
- Angka "item menu lolos" dihitung dengan menjalankan ulang logika `checkAbility` di `TheSidebar.jsx` terhadap 149 item yang punya gerbang subject di `_nav.jsx`, memakai daftar `view` milik masing-masing user.
- Hasil verifikasi reproduksi di browser masih perlu dilakukan sekali lagi setelah cache dinii dihapus, untuk memastikan sidebar benar-benar bertambah.
- Recording Jam (`https://jam.dev/c/e1b1c6d0-e104-4687-9ee6-ba2ec3f9367d`) yang sudah diperiksa berisi sesi akun `melva.pikp` di module Classrooms, bukan kasus CCA jane. Perlu timestamp spesifik bila ingin dipakai sebagai bukti tambahan.
