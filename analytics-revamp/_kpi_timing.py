"""Warm-run timing for the 6 KPI queries (5 iterations, report p50/max)."""
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect  # noqa: E402

KPIS = {
    "K1_students_graded_today": """
        SELECT count(DISTINCT student_grade_id) FROM grade
        WHERE deleted_at IS NULL AND updated_at >= date_trunc('day', now())""",
    "K2_grades_entered_7d": """
        SELECT count(*) FROM grade
        WHERE deleted_at IS NULL AND updated_at >= now() - interval '7 days'""",
    "K3_classes_no_entry_7d": """
        WITH current_ay AS (
            SELECT id FROM academic_year
            WHERE deleted_at IS NULL AND term1_start_date <= now()
            ORDER BY year DESC LIMIT 1)
        SELECT count(*) FROM class_year cy
        WHERE cy.deleted_at IS NULL AND cy.active_status = '1'
          AND cy.academic_year_id = (SELECT id FROM current_ay)
          AND NOT EXISTS (
              SELECT 1 FROM student s
              JOIN student_grade sg ON sg.student_id = s.id AND sg.deleted_at IS NULL
              JOIN grade g ON g.student_grade_id = sg.id AND g.deleted_at IS NULL
              WHERE s.current_class_year_id = cy.id AND s.deleted_at IS NULL
                AND g.updated_at >= now() - interval '7 days')""",
    "K4_lo_assessments_7d": """
        SELECT count(*) FROM learning_indicator_grade
        WHERE deleted_at IS NULL AND created_at >= now() - interval '7 days'""",
    "K5_attendance_today": """
        SELECT count(*) FROM attendance
        WHERE deleted_at IS NULL AND date = CURRENT_DATE""",
    "K6_reports_pending_finalization": """
        SELECT count(*) FROM student_report sr
        WHERE sr.deleted_at IS NULL
          AND NOT EXISTS (SELECT 1 FROM report r WHERE r.student_report_id = sr.id)""",
}

p50s = {}
with connect(readonly=True) as conn:
    with conn.cursor() as cur:
        for name, sql in KPIS.items():
            times = []
            for _ in range(5):
                t0 = time.perf_counter()
                cur.execute(sql)
                cur.fetchone()
                times.append((time.perf_counter() - t0) * 1000)
            p50s[name] = statistics.median(times)
            print(f"{name}: p50={p50s[name]:.0f}ms max={max(times):.0f}ms")

print(f"\nsum of p50 (sequential endpoint): {sum(p50s.values()):.0f}ms")
print(f"slowest p50: {max(p50s.values()):.0f}ms")