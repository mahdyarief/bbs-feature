import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
Q=[("rel", "SELECT c.relname, c.relkind, current_database() db FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.relname LIKE 'aisb%' AND n.nspname='public' ORDER BY 1"),
   ("dbs", "SELECT current_database() AS db_name, current_user AS usr")]
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for n,q in Q:
            print("###",n)
            cur.execute(q); c=[d[0] for d in cur.description]
            for r in cur.fetchall(): print(" | ".join(f"{k}={v}" for k,v in zip(c,r)))
