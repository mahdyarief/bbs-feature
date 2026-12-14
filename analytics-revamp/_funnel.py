import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect
SQL = """
WITH cay AS (SELECT id FROM academic_year WHERE deleted_at IS NULL AND term1_start_date<=now() ORDER BY year DESC LIMIT 1),
cohort AS (SELECT s.id FROM student s JOIN class_year cy ON cy.id=s.current_class_year_id
   WHERE s.deleted_at IS NULL AND cy.deleted_at IS NULL AND cy.academic_year_id=(SELECT id FROM cay))
SELECT
 (SELECT count(*) FROM cohort) cohort,
 (SELECT count(DISTINCT s.id) FROM cohort s WHERE EXISTS (SELECT 1 FROM student_report sr WHERE sr.student_id=s.id AND sr.deleted_at IS NULL)) has_sr,
 (SELECT count(DISTINCT s.id) FROM cohort s WHERE EXISTS (SELECT 1 FROM learning_indicator_grade l WHERE l.student_id=s.id AND l.deleted_at IS NULL AND l.mark IS NOT NULL AND l.academic_year_id=(SELECT id FROM cay))) has_lig_mark,
 (SELECT count(DISTINCT s.id) FROM cohort s WHERE EXISTS (SELECT 1 FROM banding_students_student bss JOIN banding b ON b.id=bss.banding_id JOIN subject_year sy ON sy.id=b.subject_year_id JOIN class_year cy2 ON cy2.id=sy.class_year_id WHERE bss.student_id=s.id AND cy2.academic_year_id=(SELECT id FROM cay))) has_banding,
 (SELECT count(DISTINCT s.id) FROM cohort s WHERE EXISTS (SELECT 1 FROM banding_students_student bss JOIN banding b ON b.id=bss.banding_id JOIN subject_year sy ON sy.id=b.subject_year_id JOIN class_year cy2 ON cy2.id=sy.class_year_id WHERE bss.student_id=s.id AND cy2.academic_year_id=(SELECT id FROM cay))
   AND EXISTS (SELECT 1 FROM learning_indicator_grade l WHERE l.student_id=s.id AND l.deleted_at IS NULL AND l.mark IS NOT NULL AND l.academic_year_id=(SELECT id FROM cay))) banding_and_lig"""
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        cur.execute(SQL); c=[d[0] for d in cur.description]; print(dict(zip(c,cur.fetchone())))
