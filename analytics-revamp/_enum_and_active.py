import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect  # noqa: E402

Q = [
    ("class_year_active_status", """
        SELECT e.enumlabel, e.enumsortorder
        FROM pg_type t JOIN pg_enum e ON e.enumtypid = t.oid
        WHERE t.typname = 'class_year_active_status_enum'
        ORDER BY e.enumsortorder"""),
    ("ay_recent", """
        SELECT id, year, term1_start_date::date t1s, term4_end_date::date t4e
        FROM academic_year WHERE deleted_at IS NULL ORDER BY year DESC LIMIT 4"""),
    ("class_year_active_breakdown", """
        SELECT cy.academic_year_id, cy.active_status::text AS active,
               count(*) AS class_years, sum(s.n) AS students
        FROM class_year cy
        LEFT JOIN (SELECT current_class_year_id, count(*) n FROM student
                   WHERE deleted_at IS NULL AND current_class_year_id IS NOT NULL
                   GROUP BY 1) s ON s.current_class_year_id = cy.id
        WHERE cy.deleted_at IS NULL
        GROUP BY 1,2 ORDER BY 1 DESC, 2 LIMIT 12"""),
    ("cohort_ay_active_without_report", """
        WITH cay AS (
            SELECT id FROM academic_year
            WHERE deleted_at IS NULL AND term1_start_date <= now()
            ORDER BY year DESC LIMIT 1
        ), active_cy AS (
            SELECT id FROM class_year
            WHERE deleted_at IS NULL AND active_status = '1'
              AND academic_year_id = (SELECT id FROM cay)
        )
        SELECT count(DISTINCT s.id) AS cohort_students,
               count(DISTINCT s.id) FILTER (WHERE NOT EXISTS (
                   SELECT 1 FROM student_report sr
                   WHERE sr.student_id = s.id AND sr.deleted_at IS NULL
               )) AS without_student_report,
               count(DISTINCT s.id) FILTER (WHERE NOT EXISTS (
                   SELECT 1 FROM student_grade sg
                   JOIN grade g ON g.student_grade_id = sg.id AND g.deleted_at IS NULL
                   WHERE sg.student_id = s.id
               )) AS without_any_grade
        FROM student s
        JOIN active_cy a ON a.id = s.current_class_year_id
        WHERE s.deleted_at IS NULL"""),
    ("term_current", """
        SELECT id, year,
               (now() >= term1_start_date AND now() < term2_start_date) AS in_term1,
               (now() >= term2_start_date AND now() < term3_start_date) AS in_term2,
               (now() >= term3_start_date AND now() < term4_start_date) AS in_term3,
               (now() >= term4_start_date AND now() < term4_end_date + interval '1 day') AS in_term4
        FROM academic_year
        WHERE deleted_at IS NULL AND term1_start_date <= now()
        ORDER BY year DESC LIMIT 2"""),
]

with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for name, sql in Q:
            print(f"\n### {name}")
            try:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                for row in cur.fetchall():
                    print(" | ".join(f"{c}={v}" for c, v in zip(cols, row)))
            except Exception as exc:  # noqa: BLE001
                conn.rollback()
                print(f"[fail] {exc}")