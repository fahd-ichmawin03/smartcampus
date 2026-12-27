from fastapi import APIRouter

from ..auth import Role
from ..campus import Session, transaction
from .courses import assigned_groups

router = APIRouter(prefix="/api/dashboard", tags=["Tableau de bord"])


def request_summary(db, user):
    if user["role"] == Role.ADMIN:
        # Administrators can see volumes, never the individual dossiers.
        rows = db.execute("SELECT status, count(*) AS n FROM campus_requests GROUP BY status")
        return {row["status"]: row["n"] for row in rows}, []

    # Both counts and the short list must be drawn from the same authorized rows.
    student = user["role"] == Role.STUDENT
    result = db.execute(
        """WITH visible AS (
               SELECT r.id, r.type_code, r.status, r.created_at
               FROM campus_requests r
               WHERE (%(student)s AND r.student_id = %(uid)s)
                  OR (%(staff)s AND EXISTS (
                      SELECT 1 FROM agent_request_permissions p
                      WHERE p.agent_id = %(uid)s AND p.request_type_code = r.type_code
                  ))
           ), totals AS (
               SELECT status, count(*) AS n FROM visible GROUP BY status
           ), preview AS (
               SELECT v.id, t.label, v.status, v.created_at
               FROM visible v JOIN request_types t ON t.code = v.type_code
               WHERE %(student)s OR v.status IN ('Soumise', 'En cours')
               ORDER BY CASE WHEN %(student)s THEN v.id END DESC, v.created_at, v.id
               LIMIT 3
           )
           SELECT (SELECT jsonb_object_agg(status, n) FROM totals) AS counts,
                  (SELECT jsonb_agg(preview) FROM preview) AS items""",
        {"student": student, "staff": user["role"] == Role.STAFF, "uid": user["id"]},
    ).fetchone()
    return result["counts"] or {}, result["items"] or []


@router.get("")
def dashboard(token: Session):
    with transaction(token) as (db, user):
        teacher = user["role"] == Role.TEACHER
        counts, items = ({}, []) if teacher else request_summary(db, user)
        announcements = db.execute(
            """SELECT a.id, a.title, a.body, a.published_at, c.label AS category,
                      count(*) OVER () AS total
               FROM announcements a JOIN announcement_categories c ON c.id = a.category_id
               WHERE a.status = 'Publiée' AND %s = ANY(a.audience)
               ORDER BY a.published_at DESC, a.id DESC LIMIT 3""",
            (user["role"],),
        ).fetchall()
        unread = db.execute(
            "SELECT count(*) AS n FROM notifications WHERE recipient_id = %s AND read_at IS NULL",
            (user["id"],),
        ).fetchone()
        result = {
            "requests_by_status": counts,
            "requests": items,
            "unread_count": unread["n"],
            "announcement_count": announcements[0]["total"] if announcements else 0,
            "announcements": [{k: v for k, v in row.items() if k != "total"} for row in announcements],
        }
        if teacher:
            result["groups"] = assigned_groups(db, user)
        if user["role"] == Role.ADMIN:
            result["accounts"] = db.execute(
                """SELECT role, count(*) AS total, count(*) FILTER (WHERE is_active) AS active
                   FROM auth_users GROUP BY role ORDER BY role"""
            ).fetchall()
        return result
