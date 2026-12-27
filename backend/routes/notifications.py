from fastapi import APIRouter, HTTPException

from ..auth import Role
from ..campus import Session, transaction

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


def unread_count(db, uid):
    return db.execute(
        "SELECT count(*) AS n FROM notifications WHERE recipient_id = %s AND read_at IS NULL",
        (uid,),
    ).fetchone()["n"]


@router.get("/unread-count")
def count(token: Session):
    with transaction(token) as (db, user):
        return {"unread_count": unread_count(db, user["id"])}


@router.get("")
def inbox(token: Session):
    with transaction(token) as (db, user):
        # Authorize targets again at read time. Old messages without a link remain readable.
        return db.execute(
            """SELECT n.id, n.created_at, n.read_at,
                      CASE WHEN n.request_id IS NOT NULL THEN 'request'
                           WHEN n.announcement_id IS NOT NULL THEN 'announcement'
                           ELSE 'info' END AS kind,
                      CASE WHEN n.request_id IS NOT NULL AND r.id IS NULL THEN 'Demande indisponible'
                           WHEN n.announcement_id IS NOT NULL AND a.id IS NULL THEN 'Annonce indisponible'
                           ELSE n.message END AS message,
                      r.id AS request_id, r.reference, t.label AS request_type,
                      a.id AS announcement_id, a.title AS announcement_title
               FROM notifications n
               LEFT JOIN campus_requests r ON r.id = n.request_id AND (
                   (%(student)s AND r.student_id = n.recipient_id)
                   OR (%(staff)s AND EXISTS (
                       SELECT 1 FROM agent_request_permissions p
                       WHERE p.agent_id = n.recipient_id AND p.request_type_code = r.type_code
                   )))
               LEFT JOIN request_types t ON t.code = r.type_code
               LEFT JOIN announcements a ON a.id = n.announcement_id
                   AND a.status = 'Publiée' AND %(role)s = ANY(a.audience)
               WHERE n.recipient_id = %(uid)s ORDER BY n.id DESC""",
            {"uid": user["id"], "role": user["role"], "student": user["role"] == Role.STUDENT,
             "staff": user["role"] == Role.STAFF},
        ).fetchall()


@router.put("/read-all", status_code=204)
def mark_all_read(token: Session):
    with transaction(token) as (db, user):
        db.execute(
            """UPDATE notifications SET read_at = statement_timestamp()
               WHERE recipient_id = %s AND read_at IS NULL""", (user["id"],)
        )


@router.put("/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, token: Session):
    with transaction(token) as (db, user):
        result = db.execute(
            """UPDATE notifications SET read_at = coalesce(read_at, clock_timestamp())
               WHERE recipient_id = %s AND id = %s""", (user["id"], notification_id)
        )
        if not result.rowcount:
            raise HTTPException(404, "Notification introuvable.")
