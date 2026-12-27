import logging
import os
import re
from contextlib import asynccontextmanager
from io import BytesIO
from unicodedata import normalize
from urllib.parse import unquote

import anyio
import pikepdf
import psycopg
from fastapi import HTTPException
from PIL import Image

from .database import DatabaseNotConfigured, connect

MAX_BYTES = 5 * 1024 * 1024
MAX_FILES = 5
TYPES = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}
logger = logging.getLogger(__name__)


def retention_days():
    value = os.getenv("ATTACHMENT_RETENTION_DAYS", "")
    return int(value) if re.fullmatch(r"[1-9][0-9]{0,3}", value) else None


def validate_filename(encoded, media_type):
    name = normalize("NFC", unquote(encoded))
    stem, _, extension = name.rpartition(".")
    if (len(name) > 120 or not re.fullmatch(r"[\w][\w ()'’-]*", stem) or stem.endswith(" ")
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM\d|LPT\d", stem, re.I)):
        raise HTTPException(422, "Utilisez un nom simple de 120 caractères maximum, avec une seule extension.")
    if extension.lower() not in TYPES or TYPES[extension.lower()] != media_type:
        raise HTTPException(415, "Choisissez un PDF, un JPEG ou un PNG avec l’extension correspondante.")
    return name


def validate_content(data, media_type):
    if not data:
        raise HTTPException(422, "Le fichier est vide.")
    try:
        if media_type == "application/pdf":
            if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
                raise ValueError
            with pikepdf.Pdf.open(BytesIO(data), attempt_recovery=False) as pdf:
                if pdf.is_encrypted or not len(pdf.pages) or len(pdf.attachments):
                    raise ValueError
        else:
            fmt = "JPEG" if media_type == "image/jpeg" else "PNG"
            ending = b"\xff\xd9" if fmt == "JPEG" else b"IEND\xaeB\x60\x82"
            if not data.endswith(ending):
                raise ValueError
            with Image.open(BytesIO(data), formats=[fmt]) as image:
                if image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                    raise ValueError
                image.verify()
            with Image.open(BytesIO(data), formats=[fmt]) as image:
                image.load()
    except (ValueError, OSError, SyntaxError, RuntimeError, pikepdf.PdfError,
            pikepdf.PasswordError, Image.DecompressionBombError):
        raise HTTPException(415, "Document invalide. Utilisez un PDF non protégé ou une image de 16 Mpx maximum.") from None


def purge_expired():
    with connect() as db:
        return db.execute(
            """WITH expired AS (
                   DELETE FROM request_attachments WHERE expires_at <= now() RETURNING id, request_id
               )
               INSERT INTO attachment_events(request_id, attachment_id, action)
               SELECT request_id, id, 'purge' FROM expired"""
        ).rowcount


async def purge_loop():
    while True:
        try:
            await anyio.to_thread.run_sync(purge_expired)
        except (DatabaseNotConfigured, psycopg.Error):
            logger.error("Purge des justificatifs indisponible. Vérifiez PostgreSQL et les migrations.")
        await anyio.sleep(3600)


@asynccontextmanager
async def lifespan(app):
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(purge_loop)
        yield
        tasks.cancel_scope.cancel()
