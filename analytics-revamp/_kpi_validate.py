"""Validate the 6 KPI queries from the PRD against prod, with timing.

Read-only. Exits non-zero if any query fails.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect  # noqa: E402

KPIS = {
    "K1_students_graded_today": """
        SELECT count(DISTINCT student_grade_id) AS value
        FROM grade
        WHERE deleted_at IS NULL
          AND updated_at >= date_trunc('day', now())""",
    "K2_grades_entered_7d": """
        SELECT count(*) AS value
        FROM grade
        WHERE deleted_at IS NULL
          AND updated_at >= now() - interval '7 days'""",
    "K3_classes_no_entry_7d": """
        WITH current_ay AS (
            SELECT id FROM academic_year
            WHERE deleted_at IS NULL AND term1_start_date <= now()
            ORDER BY year DESC LIMIT 1
        )
        SELECT count(*) AS value
        FROM class_year cy
        WHERE cy.deleted_at IS NULL
          AND cy.active_status = '1'
          AND cy.academic_year_id = (SELECT id FROM current_ay)
          AND NOT EXISTS (
              SELECT 1
              FROM student s
              JOIN student_grade sg ON sg.student_id = s.id AND sg.deleted_at IS NULL
              JOIN grade g ON g.student_grade_id = sg.id AND g.deleted_at IS NULL
              WHERE s.current_class_year_id = cy.id
                AND s.deleted_at IS NULL
                AND g.updated_at >= now() - interval '7 days'
          )""",
    "K4_lo_assessments_7d": """
        SELECT count(*) AS value
        FROM learning_indicator_grade
        WHERE deleted_at IS NULL
          AND created_at >= now() - interval '7 days'""",
    "K5_attendance_today": """
        SELECT count(*) AS value
        FROM attendance
        WHERE deleted_at IS NULL
          AND date = CURRENT_DATE""",
    "K6_reports_pending_finalization": """
        SELECT count(*) AS value
        FROM student_report sr
        WHERE sr.deleted_at IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM report r WHERE r.student_report_id = sr.id
          )""",
}

failures = 0
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for name, sql in KPIS.items():
            t0 = time.perf_counter()
            try:
                cur.execute(sql)
                value = cur.fetchone()[0]
                ms = (time.perf_counter() - t0) * 1000
                print(f"OK   {name}: value={value} ({ms:.0f} ms)")
            except Exception as exc:  # noqa: BLE001
                conn.rollback()
                failures += 1
                print(f"FAIL {name}: {exc}")

print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)