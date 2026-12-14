import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT table_name FROM information_schema.views WHERE table_schema='public' AND table_name LIKE 'view%' ORDER BY 1")
        print("\n".join(r[0] for r in cur.fetchall()))
