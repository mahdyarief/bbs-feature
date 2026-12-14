import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
name = sys.argv[1]
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT pg_get_viewdef(%s::regclass, true)", (name,))
        print(cur.fetchone()[0])
