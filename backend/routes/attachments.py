from typing import Annotated
from urllib.parse import quote, unquote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from pydantic import ValidationError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from ..attachments import MAX_BYTES, MAX_FILES, retention_days, validate_content, validate_filename
from ..auth import Role
from ..campus import Session, transaction
from .processing import authorized
from .requests import Submission, create_request

router = APIRouter(prefix="/api/requests", tags=["Justificatifs"])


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


@router.get("/{request_id}/attachments")
def attachments(request_id: int, token: Session):
    with transaction(token) as (db, user):
        item = access(db, user, request_id)
        files = db.execute(
            """SELECT id, filename, media_type, octet_length(content) AS size, created_at, expires_at
               FROM request_attachments WHERE request_id = %s AND expires_at > now()
               ORDER BY created_at DESC, id""", (request_id,),
        ).fetchall()
        return {"files": files, **limits(), "open": is_open(item)}


def limits():
    return {"max_bytes": MAX_BYTES, "max_files": MAX_FILES, "retention_days": retention_days()}


@router.get("/attachments/policy")
def policy(token: Session):
    with transaction(token, Role.STUDENT):
        return limits()


def require_retention():
    days = retention_days()
    if not days:
        raise HTTPException(503, "Dépôt indisponible tant que la durée de conservation n’est pas configurée.")
    return days


def check_upload(db, user, request_id):
    item = access(db, user, request_id, writing=True)
    days = require_retention()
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
    filename = validate_filename(unquote(request.headers.get("x-filename", "")), media_type)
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


@router.post("/{request_id}/attachments", status_code=201)
def upload(request_id: int, token: Session, file: Annotated[tuple, Depends(read_file)]):
    _, media_type, data = file
    validate_content(data, media_type)
    with transaction(token) as (db, user):
        # Recheck the session, status and quota under the request lock at commit time.
        days = check_upload(db, user, request_id)
        return store_file(db, user, request_id, file, days)


def store_file(db, user, request_id, file, days):
    filename, media_type, data = file
    row = db.execute(
        """INSERT INTO request_attachments(request_id, filename, media_type, content, expires_at)
           VALUES (%s, %s, %s, %s, now() + %s * interval '24 hours') RETURNING id, expires_at""",
        (request_id, filename, media_type, data, days),
    ).fetchone()
    audit(db, request_id, row["id"], user, "upload")
    return row


def allow_submission(token: Session):
    with transaction(token, Role.STUDENT):
        require_retention()


async def bounded_stream(request):
    # Bound the whole multipart body, including headers and text fields.
    remaining = MAX_FILES * MAX_BYTES + 64 * 1024
    async for chunk in request.stream():
        remaining -= len(chunk)
        if remaining < 0:
            raise HTTPException(413, "Le volume total des fichiers dépasse la limite autorisée.")
        yield chunk


async def read_submission(request: Request):
    parser = MultiPartParser(request.headers, bounded_stream(request), max_files=MAX_FILES,
                             max_fields=3, max_part_size=32 * 1024)
    try:
        fields = await parser.parse()
    except MultiPartException:
        raise HTTPException(422, f"Envoi invalide. Sélectionnez au maximum {MAX_FILES} fichiers.") from None
    try:
        uploads = fields.getlist("files")
        if (not uploads or fields.get("file_count") != str(len(uploads))
                or len(fields.multi_items()) != len(uploads) + 3
                or not all(isinstance(f, UploadFile) for f in uploads)):
            raise HTTPException(422, "Vérifiez la liste des justificatifs avant l’envoi.")
        try:
            form = Submission(type_code=fields.get("type_code"), description=fields.get("description"))
        except ValidationError:
            raise HTTPException(422, "Vérifiez le type et la description de votre demande.") from None
        files = []
        for index, upload in enumerate(uploads, 1):
            if upload.size > MAX_BYTES:
                raise HTTPException(413, f"Le justificatif nº {index} dépasse la limite de 5 Mo.")
            media_type = (upload.content_type or "").lower()
            try:
                name = validate_filename(upload.filename, media_type)
            except HTTPException as error:
                raise HTTPException(error.status_code, f"Justificatif nº {index} · {error.detail}") from None
            files.append((name, media_type, await upload.read()))
        return form, files
    finally:
        await fields.close()


@router.post("/with-attachments", status_code=201, dependencies=[Depends(allow_submission)])
def submit_with_attachments(token: Session, submission: Annotated[tuple, Depends(read_submission)]):
    form, files = submission
    for index, (_, media_type, data) in enumerate(files, 1):
        try:
            validate_content(data, media_type)
        except HTTPException as error:
            raise HTTPException(error.status_code, f"Justificatif nº {index} · {error.detail}") from None
    with transaction(token, Role.STUDENT) as (db, user):
        days = require_retention()
        item = create_request(db, user, form)
        for file in files:
            store_file(db, user, item["id"], file, days)
        return item


@router.get("/{request_id}/attachments/{attachment_id}")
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
