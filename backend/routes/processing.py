from typing import Literal

from fastapi import APIRouter, HTTPException

from ..auth import Role
from ..campus import Form, Session, Text, Version, transaction
from .requests import history, record

router = APIRouter(prefix="/api", tags=["Traitement"])

# Each action has exactly one starting state and one resulting state.
TRANSITIONS = {
    "start": ("Soumise", "En cours"),
    "clarify": ("En cours", "En attente de précision"),
    "reply": ("En attente de précision", "En cours"),
    "complete": ("En cours", "Complétée"),
    "reject": ("En cours", "Rejetée"),
}


class Decision(Form):
    version: Version
    action: Literal["start", "clarify", "complete", "reject"]
    comment: Text | None = None


class Reply(Form):
    version: Version
    comment: Text


def transition(db, user, item, action, version, comment):
    source, target = TRANSITIONS[action]
    if item["status"] != source or version != item["version"]:
        raise HTTPException(409, "Action impossible dans cet état. Actualisez la demande.")
    if action in ("reject", "clarify", "reply") and not comment:
        raise HTTPException(422, "Précisez le motif, la question ou la réponse.")
    updated = db.execute(
        """UPDATE campus_requests SET status = %s, version = version + 1
           WHERE id = %s RETURNING *""", (target, item["id"]),
    ).fetchone()
    record(db, user, updated, comment)
    return history(db, updated)


@router.get("/agent/requests")
def queue(token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        return db.execute(
            """SELECT r.id, reference, t.label, status, version, created_at, u.email AS student
               FROM campus_requests r JOIN request_types t ON t.code = r.type_code
               JOIN auth_users u ON u.id = r.student_id
               JOIN agent_request_permissions p ON p.request_type_code = r.type_code
               WHERE p.agent_id = %s ORDER BY r.id DESC""", (user["id"],)
        ).fetchall()


def authorized(db, user, request_id):
    item = db.execute(
        """SELECT r.*, t.label, u.email AS student FROM campus_requests r
           JOIN request_types t ON t.code = r.type_code JOIN auth_users u ON u.id = r.student_id
           JOIN agent_request_permissions p ON p.request_type_code = r.type_code
           WHERE r.id = %s AND p.agent_id = %s FOR UPDATE OF r FOR SHARE OF p""",
        (request_id, user["id"]),
    ).fetchone()
    if not item:
        raise HTTPException(404, "Demande introuvable.")
    return item


@router.get("/agent/requests/{request_id}")
def detail(request_id: int, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        return history(db, authorized(db, user, request_id))


@router.post("/agent/requests/{request_id}/actions")
def decide(request_id: int, form: Decision, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        item = authorized(db, user, request_id)
        return transition(db, user, item, form.action, form.version, form.comment)


@router.post("/requests/{request_id}/reply")
def reply(request_id: int, form: Reply, token: Session):
    with transaction(token, Role.STUDENT) as (db, user):
        item = db.execute(
            "SELECT * FROM campus_requests WHERE id = %s AND student_id = %s FOR UPDATE",
            (request_id, user["id"]),
        ).fetchone()
        if not item:
            raise HTTPException(404, "Demande introuvable.")
        return transition(db, user, item, "reply", form.version, form.comment)
