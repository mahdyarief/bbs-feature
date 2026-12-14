# Evidence & Tooling — index

## Metabase MCP (OAuth 2.1) — untuk menarik inventory kartu

| File | Fungsi |
|---|---|
| `_mcp_pkce.py` | Buat authorize URL PKCE (scope lengkap + `resource`). Jalankan → buka URL di browser → approve. |
| `_mcp_callback.py` | Listener `127.0.0.1:8765`, tangkap `code` → `_mcp_code.json`. |
| `_mcp_exchange.py` | Tukar code → token via **curl** (TLS bundle Python usang) → `_mcp_token.json`. |
| `_mcp_lib.py` | Helper init/call MCP (`get_content`, `search`, `execute_sql`, `browse_data`). |
| `_inventory_mcp.py` | Sweep 25 dashboard → kartu → `_inventory.json`. |
| `_resolve_cards.py` | Resolusi rekursif `{{#card}}` → tabel sumber → `_resolved.json`. |
| `_mcp_parse.py` | Parser `<data>` dari hasil `_mcp_lib.call` (untuk inspeksi ad-hoc). |

Token/auth file di-gitignore (`.gitignore` folder ini). Detail protokol di `notes.md` §A.

## Script DB (read-only)

Semua script di folder ini **read-only**. Pola import:

```python
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
with connect(readonly=True) as conn: ...
```

Jalankan dari folder ini: `python _funnel.py`. Script harus tetap di level ini (jalur `parents[2]`).

## Script yang mendukung dokumen

| Script | Hasil | Dipakai di |
|---|---|---|
| `_funnel.py` | funnel 1.773 → 1.559 → 542 → 541 | prd 2.2, spec Problem |
| `_level.py` | LIG vs `grade` per level (P1–P2 LIG, P3–P6 grade) | prd 2.2 tabel level |
| `_canonical.py` | cohort AY aktif, siswa tanpa grade/student_report, siswa tampil di view per AY | prd 2.2 basis populasi |
| `_enum_and_active.py` | enum `active_status`, AY aktif, cohort tanpa report/grade | prd 2.2, spec Business Rules |
| `_banding.py` | coverage grade/LIG + keanggotaan banding | prd 2.2 |
| `_dup_sr.py` | distribusi `student_report` per siswa (1–7) + coverage per AY | prd 2.2, schema §2 |
| `_snapshot_lag.py` | lag `grade`→`report`: median 21,9h / p95 75,4h / max 995,1h | prd 2.2, spec |
| `_kpi_validate.py` | nilai 6 KPI + exit code | prd 8, api-contract |
| `_kpi_timing.py` | p50/max tiap KPI (5 iterasi) | prd 8, spec NFR |
| `_kpi_c1.py` | coverage C1 = 1.040 / 1.773 | prd 8, api-contract |
| `_view_report_deps.py` | 27 view vs `report`/`student_report`/LIG | prd 2.2, schema §5 |
| `_level_prog.py` | distribusi cohort per level (prod) | prd 2.2 tabel level |
| `_aisb_check.py` | cek tabel `aisb*` di prod (hasil: tidak ada → warehouse terpisah) | prd 2.2 arsitektur |
| `_dump_view.py <name>` | DDL satu view | schema §6 |
| `_view_list.py` | daftar 27 view | schema §5 |
| `_analytic_schema2.py` | enum type, code shared lintas portal, unik per type | notes §B |
| `_gen_items_md.py` | regenerasi `_items.md` dari `_items.json` | notes §B |

## Data tersimpan

- `_inventory.json` — 25 dashboard → kartu → `query_summary` mentah.
- `_resolved.json` — resolusi nested card → tabel sumber per dashboard.
- `_wh_tables.json` — 392 tabel warehouse.
- `_items.json` — 60 analytic item live (`{type: [{code,name}]}`).
- `_items.md` — versi markdown.
- `_props.json` — `/api/metabase/properties` (62 `token-features`).

Catatan: percobaan `/api/dashboard/` gagal 401; inventaris kartu per dashboard belum ada (OQ-AR-01).

`_enum_and_active.py` tetap dipakai untuk enum `class_year.active_status`, AY aktif, dan cohort (1.773 / 214 tanpa `student_report` / 729 tanpa grade).
