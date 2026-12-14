import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
Q=[("dist", """SELECT n, count(*) students FROM (SELECT student_id, count(*) n FROM student_report WHERE deleted_at IS NULL GROUP BY 1) x GROUP BY 1 ORDER BY 1 DESC LIMIT 6"""),
 ("ay_breakdown", """SELECT cy.academic_year_id ay, count(DISTINCT s.id) students,
   count(DISTINCT s.id) FILTER (WHERE EXISTS (SELECT 1 FROM student_grade sg JOIN grade g ON g.student_grade_id=sg.id AND g.deleted_at IS NULL WHERE sg.student_id=s.id)) with_grade
   FROM student s JOIN class_year cy ON cy.id=s.current_class_year_id
   WHERE s.deleted_at IS NULL AND cy.deleted_at IS NULL AND cy.active_status::text='1'
   GROUP BY 1 ORDER BY 1 DESC LIMIT 5""")]
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for n,q in Q:
            print("###",n)
            cur.execute(q); c=[d[0] for d in cur.description]
            for r in cur.fetchall(): print(" | ".join(f"{k}={v}" for k,v in zip(c,r)))
