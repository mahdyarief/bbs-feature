import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
Q=[
("student_totals", """SELECT count(*) all_live,
   count(*) FILTER (WHERE current_class_year_id IS NOT NULL) with_cy
   FROM student WHERE deleted_at IS NULL"""),
("current_ay_cohort", """
 WITH cay AS (SELECT id FROM academic_year WHERE deleted_at IS NULL AND term1_start_date<=now() ORDER BY year DESC LIMIT 1)
 SELECT (SELECT id FROM cay) ay_id, count(DISTINCT s.id) students
 FROM student s JOIN class_year cy ON cy.id=s.current_class_year_id
 WHERE s.deleted_at IS NULL AND cy.deleted_at IS NULL AND cy.academic_year_id=(SELECT id FROM cay)"""),
("view_visible_by_ay", """SELECT academic_year, count(DISTINCT student_name) names FROM view_lo_analytics GROUP BY 1 ORDER BY 1 DESC LIMIT 4"""),
("view_visible_ay27", """SELECT count(DISTINCT student_name) names FROM view_lo_analytics WHERE academic_year='2026/2027'"""),
("no_grade_ay27", """
 WITH cay AS (SELECT id FROM academic_year WHERE deleted_at IS NULL AND term1_start_date<=now() ORDER BY year DESC LIMIT 1)
 SELECT count(DISTINCT s.id) total,
   count(DISTINCT s.id) FILTER (WHERE NOT EXISTS (
     SELECT 1 FROM student_grade sg JOIN grade g ON g.student_grade_id=sg.id AND g.deleted_at IS NULL
     WHERE sg.student_id=s.id)) no_grade,
   count(DISTINCT s.id) FILTER (WHERE NOT EXISTS (
     SELECT 1 FROM student_report sr WHERE sr.student_id=s.id AND sr.deleted_at IS NULL)) no_sr
 FROM student s JOIN class_year cy ON cy.id=s.current_class_year_id
 WHERE s.deleted_at IS NULL AND cy.deleted_at IS NULL AND cy.academic_year_id=(SELECT id FROM cay)"""),
]
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for n,q in Q:
            print("###",n)
            cur.execute(q); c=[d[0] for d in cur.description]
            for r in cur.fetchall(): print(" | ".join(f"{k}={v}" for k,v in zip(c,r)))
