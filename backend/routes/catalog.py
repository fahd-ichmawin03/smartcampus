import csv
from io import StringIO
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response
from psycopg.errors import UniqueViolation
from pydantic import Field, StrictBool

from ..auth import Role
from ..campus import Form, Session, Version, transaction

router = APIRouter(prefix="/api/admin/catalog", tags=["Catalogue administratif"])
Name = Annotated[str, Field(max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")]
Code = Annotated[str, Field(max_length=80, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]


class Category(Form):
    name: Name


class Service(Form):
    label: Name
    category_id: Annotated[int, Field(strict=True, ge=1, le=9223372036854775807)]
    target_days: Annotated[int, Field(strict=True, ge=1, le=365)]
    is_active: StrictBool


class NewService(Service):
    code: Code


class Revision(Service):
    version: Version


def volumes(db):
    return db.execute(
        """SELECT t.code, t.label, r.status, count(r.id) AS total FROM request_types t
           LEFT JOIN campus_requests r ON r.type_code = t.code
           GROUP BY t.code, t.label, r.status ORDER BY t.label, t.code, r.status"""
    ).fetchall()


@router.get("")
def catalog(token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        return {
            "categories": db.execute("SELECT id, name FROM service_categories ORDER BY name").fetchall(),
            "types": db.execute(
                """SELECT code, label, category_id, target_days, is_active, catalog_version AS version
                   FROM request_types ORDER BY label, code"""
            ).fetchall(),
            "volumes": volumes(db),
        }


@router.post("/categories", status_code=201)
def add_category(form: Category, token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        try:
            return db.execute("INSERT INTO service_categories(name) VALUES (%s) RETURNING id",
                              (form.name,)).fetchone()
        except UniqueViolation:
            raise HTTPException(409, "Cette catégorie existe déjà.") from None


def check_category(db, category_id):
    if not db.execute("SELECT id FROM service_categories WHERE id = %s FOR KEY SHARE", (category_id,)).fetchone():
        raise HTTPException(422, "Catégorie inconnue.")


@router.post("/types", status_code=201)
def add_service(form: NewService, token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        check_category(db, form.category_id)
        try:
            return db.execute(
                """INSERT INTO request_types(code,label,category_id,target_days,is_active)
                   VALUES (%(code)s,%(label)s,%(category_id)s,%(target_days)s,%(is_active)s) RETURNING code""",
                form.model_dump(),
            ).fetchone()
        except UniqueViolation:
            raise HTTPException(409, "Ce code service existe déjà.") from None


@router.put("/types/{code}", status_code=204)
def update_service(code: str, form: Revision, token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        check_category(db, form.category_id)
        current = db.execute("SELECT catalog_version FROM request_types WHERE code=%s FOR UPDATE", (code,)).fetchone()
        if not current:
            raise HTTPException(404, "Service introuvable.")
        if current["catalog_version"] != form.version:
            raise HTTPException(409, "Ce service a changé. Actualisez le catalogue.")
        db.execute(
            """UPDATE request_types SET label=%(label)s, category_id=%(category_id)s, target_days=%(target_days)s,
               is_active=%(is_active)s, catalog_version=catalog_version+1 WHERE code=%(code)s""",
            {**form.model_dump(), "code": code},
        )


@router.get("/volumes.csv")
def export_volumes(token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        rows = volumes(db)
    output = StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["Code", "Type", "Statut", "Demandes"])
    for row in rows:
        cells = [row["code"], row["label"], row["status"] or "Aucune demande"]
        writer.writerow([("'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text)
                         for text in cells] + [row["total"]])
    return Response("\ufeff" + output.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="volumes-services.csv"', "Cache-Control": "no-store",
    })
