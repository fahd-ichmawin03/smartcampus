from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from ..attachments import MAX_BYTES, MAX_FILES, retention_days, validate_content, validate_filename
from ..auth import Role
from ..campus import Session, transaction
from .processing import authorized

router = APIRouter(prefix="/api/requests/{request_id}/attachments", tags=["Justificatifs"])


def access(db, user, request_id, *, writing=False):
    if user["role"] == Role.STAFF and not writing:
        return authorized(db, user, request_id)
    if user["role"] != Role.STUDENT:
        raise HTTPException(403, "Accès aux justificatifs refusé.")
    query = "SELECT status FROM campus_requests WHERE id = %s AND student_id = %s"
    if writing:
        query += " FOR UPDATE"
    item = db.execute(query, (request_id, user["id"])).fetchone()
    if not item:
        raise HTTPException(404, "Demande introuvable.")
    return item


def is_open(item):
    return item["status"] not in ("Complétée", "Rejetée")


def audit(db, request_id, attachment_id, user, action):
    db.execute(
        "INSERT INTO attachment_events(request_id, attachment_id, actor_id, action) VALUES (%s, %s, %s, %s)",
        (request_id, attachment_id, user["id"], action),
    )


@router.get("")
def attachments(request_id: int, token: Session):
    with transaction(token) as (db, user):
        item = access(db, user, request_id)
        files = db.execute(
            """SELECT id, filename, media_type, octet_length(content) AS size, created_at, expires_at
               FROM request_attachments WHERE request_id = %s AND expires_at > now()
               ORDER BY created_at DESC, id""", (request_id,),
        ).fetchall()
        return {"files": files, "max_bytes": MAX_BYTES, "max_files": MAX_FILES,
                "retention_days": retention_days(), "open": is_open(item)}


def check_upload(db, user, request_id):
    item = access(db, user, request_id, writing=True)
    days = retention_days()
    if not days:
        raise HTTPException(503, "Dépôt indisponible tant que la durée de conservation n’est pas configurée.")
    if not is_open(item):
        raise HTTPException(409, "Cette demande est clôturée.")
    count = db.execute(
        "SELECT count(*) AS n FROM request_attachments WHERE request_id = %s AND expires_at > now()",
        (request_id,),
    ).fetchone()
    if count["n"] >= MAX_FILES:
        raise HTTPException(409, "Nombre maximal de justificatifs atteint.")
    return days


def preflight(request_id: int, token: Session):
    # Do not keep a database connection open while the browser sends the file.
    with transaction(token) as (db, user):
        check_upload(db, user, request_id)


async def read_file(request: Request, permission=Depends(preflight)):
    media_type = request.headers.get("content-type", "").lower()
    filename = validate_filename(request.headers.get("x-filename", ""), media_type)
    length = request.headers.get("content-length")
    too_large = HTTPException(413, "Le fichier dépasse la limite de 5 Mo.")
    if length and (not length.isdecimal() or len(length) > 10 or int(length) > MAX_BYTES):
        raise too_large
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise too_large
        data.extend(chunk)
    return filename, media_type, bytes(data)


@router.post("", status_code=201)
def upload(request_id: int, token: Session, file: Annotated[tuple, Depends(read_file)]):
    filename, media_type, data = file
    validate_content(data, media_type)
    with transaction(token) as (db, user):
        # Recheck the session, status and quota under the request lock at commit time.
        days = check_upload(db, user, request_id)
        row = db.execute(
            """INSERT INTO request_attachments(request_id, filename, media_type, content, expires_at)
               VALUES (%s, %s, %s, %s, now() + %s * interval '24 hours') RETURNING id, expires_at""",
            (request_id, filename, media_type, data, days),
        ).fetchone()
        audit(db, request_id, row["id"], user, "upload")
        return row


@router.get("/{attachment_id}")
def download(request_id: int, attachment_id: UUID, token: Session):
    with transaction(token) as (db, user):
        access(db, user, request_id)
        row = db.execute(
            """SELECT filename, media_type, content FROM request_attachments
               WHERE request_id = %s AND id = %s AND expires_at > now() FOR SHARE""",
            (request_id, attachment_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Justificatif introuvable ou expiré.")
        audit(db, request_id, attachment_id, user, "download")
        return Response(row["content"], media_type=row["media_type"], headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["filename"], safe=""),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        })
