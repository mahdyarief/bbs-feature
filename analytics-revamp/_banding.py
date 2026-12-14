import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
Q=[
("grade_coverage", """SELECT count(*) n, count(*) FILTER (WHERE x=0) zero_names FROM (SELECT student_name, count(*) x FROM view_lo_analytics WHERE academic_year='2026/2027' GROUP BY 1) t"""),
("banding_members_ay27", """
 WITH cay AS (SELECT id FROM academic_year WHERE deleted_at IS NULL AND term1_start_date<=now() ORDER BY year DESC LIMIT 1),
 cy27 AS (SELECT id FROM class_year WHERE deleted_at IS NULL AND academic_year_id=(SELECT id FROM cay))
 SELECT count(DISTINCT s.id) students,
   count(DISTINCT s.id) FILTER (WHERE EXISTS (SELECT 1 FROM banding_students_student bss JOIN banding b ON b.id=bss.banding_id JOIN subject_year sy ON sy.id=b.subject_year_id WHERE bss.student_id=s.id AND sy.class_year_id IN (SELECT id FROM cy27))) in_banding
 FROM student s JOIN class_year cy ON cy.id=s.current_class_year_id
 WHERE s.deleted_at IS NULL AND cy.deleted_at IS NULL AND cy.academic_year_id=(SELECT id FROM cay)"""),
("lig_with_mark", """SELECT count(*) rows_all,
   count(*) FILTER (WHERE mark IS NOT NULL) with_mark,
   count(*) FILTER (WHERE student_report_id IS NULL) null_sr
   FROM learning_indicator_grade WHERE deleted_at IS NULL"""),
("lig_ay27", """SELECT count(*) n, count(DISTINCT student_id) students, count(*) FILTER (WHERE mark IS NOT NULL) with_mark
   FROM learning_indicator_grade WHERE deleted_at IS NULL AND academic_year_id=27"""),
("lodash", """SELECT count(DISTINCT student_id) lig_students FROM learning_indicator_grade WHERE deleted_at IS NULL AND academic_year_id=27"""),
]
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for n,q in Q:
            print("###",n)
            try:
                cur.execute(q); c=[d[0] for d in cur.description]
                for r in cur.fetchall(): print(" | ".join(f"{k}={v}" for k,v in zip(c,r)))
            except Exception as e:
                conn.rollback(); print("[fail]",e)
