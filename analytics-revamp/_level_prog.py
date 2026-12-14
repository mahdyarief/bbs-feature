import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
SQL = """
WITH cay AS (SELECT id FROM academic_year WHERE deleted_at IS NULL AND term1_start_date<=now() ORDER BY year DESC LIMIT 1)
SELECT ml.name level, count(DISTINCT s.id) students
FROM student s JOIN class_year cy ON cy.id=s.current_class_year_id
JOIN master_level ml ON ml.id=cy.master_level_id
WHERE s.deleted_at IS NULL AND cy.deleted_at IS NULL AND cy.academic_year_id=(SELECT id FROM cay)
GROUP BY 1 ORDER BY 1"""
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        cur.execute(SQL)
        for r in cur.fetchall(): print(r[0],'|',r[1])
