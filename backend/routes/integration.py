import os
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException

from ..auth import Role
from ..campus import Form, Session, transaction
from ..si import Demo, run

router = APIRouter(prefix="/api/admin/si", tags=["SI de démonstration"])


class Approval(Form):
    preview: UUID
    confirm: Literal[True]


def enabled():
    return os.getenv("SC_SI_DEMO") == "1"


@router.get("")
def state(token: Session):
    with transaction(token, Role.ADMIN) as (db, _):
        if not enabled():
            return {"enabled": False, "history": []}
        rows = db.execute("SELECT stamp,mode,report FROM si_runs ORDER BY stamp DESC LIMIT 10").fetchall()
        return {"enabled": True, "history": rows}


def sync(token, preview=None):
    with transaction(token, Role.ADMIN) as (db, admin):
        if not enabled():
            raise HTTPException(404, "Démonstration désactivée.")
        return run(db, admin["id"], Demo(), preview)


@router.post("/preview")
def preview(token: Session):
    return sync(token)


@router.post("/apply")
def apply(form: Approval, token: Session):
    return sync(token, form.preview)
