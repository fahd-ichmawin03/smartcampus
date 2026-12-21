from contextlib import contextmanager
from typing import Annotated

import psycopg
from fastapi import Depends, HTTPException, Response
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from .auth import invalid_session, session_digest
from .database import DatabaseNotConfigured, connect


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", str_min_length=1, str_max_length=5000)


Text = Annotated[str, Field(pattern=r"^[^\x00]+$")]
Version = Annotated[int, Field(strict=True, ge=1, le=2147483647)]


@contextmanager
def transaction(digest, role=None):
    try:
        with connect() as db:
            db.row_factory = dict_row
            # Keep the role and session valid until the write and its side effects commit.
            user = db.execute(
                """SELECT u.id, u.role FROM auth_sessions s JOIN auth_users u ON u.id = s.user_id
                   WHERE s.token_hash = %s AND s.expires_at > now() AND u.is_active
                   FOR SHARE OF u, s""", (digest,),
            ).fetchone()
            if not user:
                raise invalid_session()
            if role and user["role"] != role:
                raise HTTPException(403, "Votre rôle ne permet pas cette opération.")
            yield db, user
    except (DatabaseNotConfigured, psycopg.Error):
        raise HTTPException(503, "Service indisponible. Réessayez dans un instant.") from None


def session(response: Response, digest: bytes = Depends(session_digest)):
    response.headers["Cache-Control"] = "no-store"
    return digest


Session = Annotated[bytes, Depends(session)]
