import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
Q=[("lig_by_level", """
 WITH cay AS (SELECT id FROM academic_year WHERE deleted_at IS NULL AND term1_start_date<=now() ORDER BY year DESC LIMIT 1)
 SELECT ml.name level, count(DISTINCT s.id) cohort,
   count(DISTINCT s.id) FILTER (WHERE EXISTS (SELECT 1 FROM learning_indicator_grade l WHERE l.student_id=s.id AND l.deleted_at IS NULL AND l.academic_year_id=(SELECT id FROM cay))) with_lig,
   count(DISTINCT s.id) FILTER (WHERE EXISTS (SELECT 1 FROM student_grade sg JOIN grade g ON g.student_grade_id=sg.id AND g.deleted_at IS NULL WHERE sg.student_id=s.id)) with_grade
 FROM student s JOIN class_year cy ON cy.id=s.current_class_year_id
 JOIN master_level ml ON ml.id=cy.master_level_id
 WHERE s.deleted_at IS NULL AND cy.deleted_at IS NULL AND cy.academic_year_id=(SELECT id FROM cay)
 GROUP BY 1 ORDER BY 1""")]
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for n,q in Q:
            print("###",n)
            cur.execute(q); c=[d[0] for d in cur.description]
            for r in cur.fetchall(): print(" | ".join(f"{k}={v}" for k,v in zip(c,r)))
