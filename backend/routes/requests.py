from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import Field

from ..auth import Role
from ..campus import Form, Session, Text, transaction

router = APIRouter(prefix="/api/requests", tags=["Demandes"])


class Submission(Form):
    type_code: Text = Field(max_length=255)
    description: Text


def record(db, user, item, comment=None):
    db.execute(
        """INSERT INTO request_history(request_id, version, actor_id, actor_role, status, comment)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (item["id"], item["version"], user["id"], user["role"], item["status"], comment),
    )
    if user["role"] == Role.STUDENT:
        action = "Nouvelle demande" if item["version"] == 1 else "Réponse de l’étudiant"
        db.execute(
            """INSERT INTO notifications(recipient_id, request_id, message)
               SELECT u.id, %s, %s FROM agent_request_permissions p
               JOIN auth_users u ON u.id = p.agent_id
               WHERE p.request_type_code = %s AND u.role = %s AND u.is_active""",
            (item["id"], f"{action} · {item['reference']}", item["type_code"], Role.STAFF.value),
        )
    else:
        db.execute(
            "INSERT INTO notifications(recipient_id, request_id, message) VALUES (%s, %s, %s)",
            (item["student_id"], item["id"], f"{item['reference']} · {item['status']}"),
        )


def history(db, item):
    item["history"] = db.execute(
        """SELECT version, actor_id, actor_role, status, comment, occurred_at
           FROM request_history WHERE request_id = %s ORDER BY version""", (item["id"],)
    ).fetchall()
    return item


@router.get("/types")
def active_types(token: Session):
    with transaction(token, Role.STUDENT) as (db, _):
        return db.execute(
            "SELECT code, label FROM request_types WHERE is_active ORDER BY label, code"
        ).fetchall()


@router.post("", status_code=201)
def submit(form: Submission, token: Session):
    with transaction(token, Role.STUDENT) as (db, user):
        return create_request(db, user, form)


def create_request(db, user, form):
    active = db.execute(
        "SELECT code FROM request_types WHERE code = %s AND is_active FOR SHARE",
        (form.type_code,),
    ).fetchone()
    if not active:
        raise HTTPException(422, "Type de demande inconnu ou inactif.")
    item = db.execute(
        """INSERT INTO campus_requests(reference, student_id, type_code, description)
           VALUES (%s, %s, %s, %s) RETURNING *""",
        ("DEM-" + uuid4().hex.upper(), user["id"], form.type_code, form.description),
    ).fetchone()
    record(db, user, item)
    return item


@router.get("")
def my_requests(token: Session):
    with transaction(token, Role.STUDENT) as (db, user):
        return db.execute(
            """SELECT r.id, reference, t.label, status, version, created_at
               FROM campus_requests r JOIN request_types t ON t.code = r.type_code
               WHERE student_id = %s ORDER BY r.id DESC""", (user["id"],)
        ).fetchall()


@router.get("/{request_id}")
def my_request(request_id: int, token: Session):
    with transaction(token, Role.STUDENT) as (db, user):
        item = db.execute(
            """SELECT r.*, t.label FROM campus_requests r JOIN request_types t ON t.code = r.type_code
               WHERE r.id = %s AND student_id = %s FOR SHARE OF r""", (request_id, user["id"])
        ).fetchone()
        if not item:
            raise HTTPException(404, "Demande introuvable.")
        return history(db, item)
