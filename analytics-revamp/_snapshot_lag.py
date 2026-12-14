import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "binabangsa-db-tools"))
from db.connection import connect  # noqa: E402

Q = [
    ("snapshot_empty_distribution", """
        SELECT report_type::text AS report_type,
               count(*) AS total,
               count(*) FILTER (WHERE grade_snapshot IS NULL OR grade_snapshot::text IN ('null', '{}')) AS empty_snapshot,
               max(created_at) AS newest
        FROM report GROUP BY 1 ORDER BY 1"""),
    ("lag", """
        WITH per_sr AS (
            SELECT sr.id AS sr_id, max(r.created_at) AS last_report_at
            FROM student_report sr
            JOIN report r ON r.student_report_id = sr.id
            WHERE sr.deleted_at IS NULL
            GROUP BY 1
        ), per_sr_grade AS (
            SELECT sg.student_report_id AS sr_id, max(g.updated_at) AS last_grade_at
            FROM student_grade sg
            JOIN grade g ON g.student_grade_id = sg.id AND g.deleted_at IS NULL
            GROUP BY 1
        )
        SELECT count(*) AS joined_srs,
               count(*) FILTER (WHERE g.last_grade_at > s.last_report_at) AS grade_newer,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY
                   EXTRACT(epoch FROM (g.last_grade_at - s.last_report_at)) / 86400.0)
                   FILTER (WHERE g.last_grade_at > s.last_report_at)::numeric, 1) AS median_lag_days,
               round(percentile_cont(0.95) WITHIN GROUP (ORDER BY
                   EXTRACT(epoch FROM (g.last_grade_at - s.last_report_at)) / 86400.0)
                   FILTER (WHERE g.last_grade_at > s.last_report_at)::numeric, 1) AS p95_lag_days,
               round(max(EXTRACT(epoch FROM (g.last_grade_at - s.last_report_at)) / 86400.0)::numeric, 1) AS max_lag_days
        FROM per_sr s JOIN per_sr_grade g USING (sr_id)
        WHERE g.last_grade_at > s.last_report_at"""),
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