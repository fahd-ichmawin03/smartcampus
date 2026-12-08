import hashlib
import hmac
import secrets
from enum import Enum

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

from .database import DatabaseNotConfigured, connect

router = APIRouter(prefix="/api", tags=["authentification"])
bearer = HTTPBearer(auto_error=False)
SESSION_SECONDS = 8 * 60 * 60
INVALID_CREDENTIALS = "Mot de passe ou e-mail incorrect"


class Role(str, Enum):
    STUDENT = "Étudiant"
    STAFF = "Agent administratif"
    ADMIN = "Administrateur"


def normalize_email(email: str) -> str:
    return email.strip().lower()


def derive_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**17, r=8, p=1,
        maxmem=256 * 1024**2, dklen=32,
    )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{derive_password(password, salt).hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt, digest = stored.split(":")
    return hmac.compare_digest(derive_password(password, bytes.fromhex(salt)), bytes.fromhex(digest))


# Apply the same password hashing cost to unrecognized email addresses.
DUMMY_HASH = f"{secrets.token_hex(16)}:{secrets.token_hex(32)}"


class UserLogin(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, email):
        if isinstance(email, str):
            return normalize_email(email)
        return email


def token_digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def invalid_session():
    return HTTPException(401, "Session invalide ou expirée", headers={"WWW-Authenticate": "Bearer"})


def session_digest(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        raise invalid_session()
    return token_digest(credentials.credentials)


def unavailable():
    return HTTPException(503, "Service d’authentification indisponible")


@router.post("/login")
def login(user: UserLogin, response: Response):
    email = user.email
    if "\x00" in email:
        raise HTTPException(401, INVALID_CREDENTIALS)

    try:
        with connect() as db:
            db.execute(
                "INSERT INTO auth_login_attempts (email) VALUES (%s) ON CONFLICT DO NOTHING",
                (email,),
            )
            failures, = db.execute(
                "SELECT failures FROM auth_login_attempts WHERE email = %s FOR UPDATE",
                (email,),
            ).fetchone()
            account = db.execute(
                "SELECT id, password_hash, is_active FROM auth_users WHERE email = %s",
                (email,),
            ).fetchone()
            matches = password_matches(user.password, account[1] if account else DUMMY_HASH)
            authenticated = account is not None and account[2] and matches
            db.execute(
                "UPDATE auth_login_attempts SET failures = %s WHERE email = %s",
                (0 if authenticated else failures + 1, email),
            )
            if authenticated:
                token = secrets.token_urlsafe(32)
                db.execute(
                    """INSERT INTO auth_sessions (token_hash, user_id, expires_at)
                       VALUES (%s, %s, now() + %s * interval '1 second')""",
                    (token_digest(token), account[0], SESSION_SECONDS),
                )
            elif failures == 2:
                db.execute(
                    """INSERT INTO auth_security_events (email, event_type)
                       VALUES (%s, 'three_consecutive_login_failures')""",
                    (email,),
                )
    except (DatabaseNotConfigured, psycopg.Error):
        raise unavailable() from None

    if not authenticated:
        raise HTTPException(401, INVALID_CREDENTIALS, headers={"WWW-Authenticate": "Bearer"})
    response.headers["Cache-Control"] = "no-store"
    return {
        "status": "success", "message": "Connexion réussie",
        "access_token": token, "token_type": "bearer", "expires_in": SESSION_SECONDS,
    }


@router.get("/me")
def current_user(response: Response, digest: bytes = Depends(session_digest)):
    try:
        with connect() as db:
            account = db.execute(
                """SELECT u.id, u.email, u.role FROM auth_sessions s
                   JOIN auth_users u ON u.id = s.user_id
                   WHERE s.token_hash = %s AND s.expires_at > now() AND u.is_active""",
                (digest,),
            ).fetchone()
    except (DatabaseNotConfigured, psycopg.Error):
        raise unavailable() from None
    if account is None:
        raise invalid_session()
    response.headers["Cache-Control"] = "no-store"
    return {"id": account[0], "email": account[1], "role": account[2]}


def require_admin(user: dict = Depends(current_user)):
    if user["role"] != Role.ADMIN:
        raise HTTPException(403, "Accès réservé aux administrateurs")
    return user


@router.post("/logout", status_code=204)
def logout(digest: bytes = Depends(session_digest)):
    try:
        with connect() as db:
            db.execute("DELETE FROM auth_sessions WHERE token_hash = %s", (digest,))
    except (DatabaseNotConfigured, psycopg.Error):
        raise unavailable() from None
