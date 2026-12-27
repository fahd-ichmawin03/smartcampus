import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import Field

from ..auth import Role
from ..campus import Form, Session, Text, Version, transaction

router = APIRouter(prefix="/api/announcements", tags=["Annonces"])


class Category(Form):
    label: Text = Field(max_length=80)


class Announcement(Form):
    title: Text = Field(max_length=160)
    body: Text
    category_id: int = Field(gt=0)
    audience: set[Role] = Field(min_length=1)


class Edit(Announcement):
    version: Version


class Change(Form):
    version: Version


@router.get("/categories")
def categories(token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        return db.execute(
            """SELECT id, label, creator_id = %s AS mine FROM announcement_categories
               ORDER BY label""", (user["id"],)
        ).fetchall()


@router.post("/categories", status_code=201)
def add_category(form: Category, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        result = db.execute(
            """INSERT INTO announcement_categories(label, creator_id) VALUES (%s, %s)
               ON CONFLICT DO NOTHING RETURNING id""", (form.label, user["id"])
        ).fetchone()
        if not result:
            raise HTTPException(409, "Cette catégorie existe déjà.")
        return result


@router.put("/categories/{category_id}")
def rename_category(category_id: int, form: Category, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        try:
            result = db.execute(
                """UPDATE announcement_categories SET label = %s
                   WHERE id = %s AND creator_id = %s RETURNING id""",
                (form.label, category_id, user["id"]),
            ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409, "Cette catégorie existe déjà.") from None
        if not result:
            raise HTTPException(404, "Catégorie introuvable.")
        return result


@router.get("")
def announcements(token: Session, mine: bool = False):
    with transaction(token, Role.STAFF if mine else None) as (db, user):
        return db.execute(
            """SELECT a.id, a.title, a.body, a.status, a.version, a.published_at,
                      a.category_id, c.label AS category, a.audience
               FROM announcements a JOIN announcement_categories c ON c.id = a.category_id
               WHERE CASE WHEN %s THEN a.author_id = %s
                          ELSE a.status = 'Publiée' AND %s = ANY(a.audience) END
               ORDER BY a.published_at DESC NULLS FIRST, a.id DESC""",
            (mine, user["id"], user["role"]),
        ).fetchall()


def values(db, form):
    if not db.execute("SELECT id FROM announcement_categories WHERE id = %s FOR KEY SHARE",
                      (form.category_id,)).fetchone():
        raise HTTPException(422, "Catégorie inconnue.")
    return form.title, form.body, form.category_id, sorted(role.value for role in form.audience)


@router.post("", status_code=201)
def create(form: Announcement, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        return db.execute(
            """INSERT INTO announcements(title, body, category_id, audience, author_id)
               VALUES (%s, %s, %s, %s, %s) RETURNING id, status, version""",
            (*values(db, form), user["id"]),
        ).fetchone()


def owned(db, user, item_id, version):
    item = db.execute(
        "SELECT * FROM announcements WHERE id = %s AND author_id = %s FOR UPDATE",
        (item_id, user["id"]),
    ).fetchone()
    if not item:
        raise HTTPException(404, "Annonce introuvable.")
    if item["version"] != version or item["status"] == "Archivée":
        raise HTTPException(409, "Annonce archivée ou modifiée. Actualisez la liste.")
    return item


@router.put("/{item_id}")
def edit(item_id: int, form: Edit, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        item = owned(db, user, item_id, form.version)
        if item["status"] == "Publiée" and set(item["audience"]) != form.audience:
            raise HTTPException(409, "L’audience est fixée à la publication.")
        return db.execute(
            """UPDATE announcements SET title = %s, body = %s, category_id = %s, audience = %s,
                      version = version + 1 WHERE id = %s RETURNING id, status, version""",
            (*values(db, form), item_id),
        ).fetchone()


@router.post("/{item_id}/publish")
def publish(item_id: int, form: Change, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        item = owned(db, user, item_id, form.version)
        if item["status"] != "Brouillon":
            raise HTTPException(409, "Annonce déjà publiée.")
        result = db.execute(
            """UPDATE announcements SET status = 'Publiée', published_at = clock_timestamp(),
                      version = version + 1 WHERE id = %s RETURNING id, status, version""", (item_id,)
        ).fetchone()
        db.execute(
            """INSERT INTO notifications(recipient_id, announcement_id, message)
               SELECT id, %s, %s FROM auth_users WHERE is_active AND role = ANY(%s)""",
            (item_id, "Nouvelle annonce · " + item["title"], item["audience"]),
        )
        return result


@router.post("/{item_id}/archive")
def archive(item_id: int, form: Change, token: Session):
    with transaction(token, Role.STAFF) as (db, user):
        owned(db, user, item_id, form.version)
        return db.execute(
            """UPDATE announcements SET status = 'Archivée', version = version + 1
               WHERE id = %s RETURNING id, status, version""", (item_id,)
        ).fetchone()
