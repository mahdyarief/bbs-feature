"""Which analytics views read the finalized `report` table vs raw grade tables."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect  # noqa: E402

with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema='public' AND table_type='VIEW' AND table_name LIKE 'view%' ORDER BY 1")
        views = [r[0] for r in cur.fetchall()]
        print(f"{len(views)} views\n")
        print(f"{'view':40} {'report':7} {'student_report':15} {'report_status':14} grade ligg")
        for v in views:
            cur.execute("SELECT pg_get_viewdef(%s::regclass, true)", (v,))
            ddl = (cur.fetchone()[0] or "").lower()
            # refs to the finalized report table (not student_report)
            refs_report = len(re.findall(r"\breport\b(?!_)", ddl))
            print(f"{v:40} {refs_report:<7} "
                  f"{'yes' if 'student_report' in ddl else '-':15} "
                  f"{'yes' if 'report_status' in ddl else '-':14} "
                  f"{'yes' if 'learning_indicator_grade' in ddl else '-'}")