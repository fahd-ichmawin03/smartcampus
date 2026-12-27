from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import Field, HttpUrl, field_validator

from ..auth import Role
from ..campus import Form, Session, Text, transaction

router = APIRouter(prefix="/api", tags=["Cours et groupes"])


class Group(Form):
    course: Annotated[Text, Field(max_length=120)]
    name: Annotated[Text, Field(max_length=80)]


class Resource(Form):
    title: Annotated[Text, Field(max_length=160)]
    body: Text
    url: HttpUrl | None = None

    @field_validator("url")
    @classmethod
    def secure_link(cls, url):
        if url and (url.scheme != "https" or url.username or url.password):
            raise ValueError("Utilisez un lien HTTPS sans identifiants.")
        return url


@router.get("/admin/groups")
def all_groups(token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        return db.execute(
            """SELECT g.id, g.course, g.name,
                      ARRAY(SELECT m.user_id FROM course_members m WHERE m.group_id = g.id) AS members
               FROM course_groups g ORDER BY g.course, g.name"""
        ).fetchall()


@router.post("/admin/groups", status_code=201)
def create_group(form: Group, token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        group = db.execute(
            "INSERT INTO course_groups(course, name) VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING id",
            (form.course, form.name),
        ).fetchone()
        if not group:
            raise HTTPException(409, "Ce groupe existe déjà pour ce cours.")
        return group


@router.put("/admin/groups/{group_id}/members/{user_id}", status_code=204)
def assign(group_id: int, user_id: int, token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        account = db.execute(
            "SELECT role FROM auth_users WHERE id = %s AND is_active FOR SHARE", (user_id,)
        ).fetchone()
        if not account or account["role"] not in (Role.TEACHER, Role.STUDENT):
            raise HTTPException(422, "Sélectionnez un enseignant ou un étudiant actif.")
        if not db.execute("SELECT id FROM course_groups WHERE id = %s FOR KEY SHARE", (group_id,)).fetchone():
            raise HTTPException(404, "Groupe introuvable.")
        db.execute(
            """INSERT INTO course_members(group_id, user_id, role) VALUES (%s, %s, %s)
               ON CONFLICT (group_id, user_id) DO UPDATE SET role = excluded.role""",
            (group_id, user_id, account["role"]),
        )


@router.delete("/admin/groups/{group_id}/members/{user_id}", status_code=204)
def revoke(group_id: int, user_id: int, token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        db.execute("DELETE FROM course_members WHERE group_id = %s AND user_id = %s", (group_id, user_id))


def assigned_groups(db, user):
    return db.execute(
        """SELECT g.id, g.course, g.name,
                  (SELECT count(*) FROM course_resources r WHERE r.group_id = g.id) AS resource_count
           FROM course_members m JOIN course_groups g ON g.id = m.group_id
           WHERE m.user_id = %s AND m.role = %s ORDER BY g.course, g.name""",
        (user["id"], user["role"]),
    ).fetchall()


@router.get("/groups")
def my_groups(token: Session):
    with transaction(token) as (db, user):
        if user["role"] not in (Role.TEACHER, Role.STUDENT):
            raise HTTPException(403, "Accès aux cours réservé aux enseignants et étudiants.")
        return assigned_groups(db, user)


def require_member(db, user, group_id):
    # Keep the membership valid until the read or publication commits.
    member = db.execute(
        "SELECT 1 FROM course_members WHERE group_id = %s AND user_id = %s AND role = %s FOR SHARE",
        (group_id, user["id"], user["role"]),
    ).fetchone()
    if not member:
        raise HTTPException(403, "Vous n’avez pas accès à ce groupe.")


@router.get("/groups/{group_id}/resources")
def resources(group_id: int, token: Session):
    with transaction(token) as (db, user):
        require_member(db, user, group_id)
        return db.execute(
            """SELECT id, title, body, url, published_at FROM course_resources
               WHERE group_id = %s ORDER BY id DESC""", (group_id,)
        ).fetchall()


@router.post("/groups/{group_id}/resources", status_code=201)
def publish(group_id: int, form: Resource, token: Session):
    with transaction(token, Role.TEACHER) as (db, user):
        require_member(db, user, group_id)
        return db.execute(
            """INSERT INTO course_resources(group_id, author_id, title, body, url)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (group_id, user["id"], form.title, form.body, str(form.url) if form.url else None),
        ).fetchone()
