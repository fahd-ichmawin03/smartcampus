from fastapi import APIRouter, HTTPException

from ..campus import Session, transaction

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def inbox(token: Session):
    with transaction(token) as (db, user):
        return db.execute(
            """SELECT id, message, created_at, read_at FROM notifications
               WHERE recipient_id = %s ORDER BY id DESC""", (user["id"],)
        ).fetchall()


@router.put("/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, token: Session):
    with transaction(token) as (db, user):
        result = db.execute(
            """UPDATE notifications SET read_at = coalesce(read_at, clock_timestamp())
               WHERE recipient_id = %s AND id = %s""", (user["id"], notification_id)
        )
        if not result.rowcount:
            raise HTTPException(404, "Notification introuvable.")
