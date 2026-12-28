"""Mesures par processus, sans paramètres de requête ni identité."""
from datetime import datetime, timezone
import json
import logging
import os
from time import perf_counter
from uuid import uuid4

from fastapi import HTTPException, Response
from prometheus_client import Counter, Histogram, CONTENT_TYPE_LATEST, generate_latest
import psycopg

from .database import DatabaseNotConfigured, connect

log = logging.getLogger("smartcampus.http")
if not log.handlers:
    log.addHandler(logging.StreamHandler())
log.setLevel(logging.INFO)
log.propagate = False

requests = Counter("campus_requests", "Réponses HTTP", ["method", "route", "status"])
latency = Histogram("campus_seconds", "Temps des requêtes", ["method", "route"])
methods = {"GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"}


def readiness():
    try:
        with connect(timeout=2) as db:
            db.execute("SET LOCAL statement_timeout = '1500ms'")
            db.execute("SELECT 1")
    except (DatabaseNotConfigured, psycopg.Error):
        raise HTTPException(503, "Indisponible") from None
    return {"status": "ready"}


def live():
    return {"status": "live"}


def metrics():
    if os.getenv("SC_METRICS") != "1":
        raise HTTPException(404)
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


class Traffic:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = perf_counter()
        status = 500
        request_id = uuid4().hex

        async def respond(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message.setdefault("headers", []).append((b"x-request-id", request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, respond)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            method = scope["method"] if scope["method"] in methods else "OTHER"
            duration = perf_counter() - started
            requests.labels(method, route, str(status // 100) + "xx").inc()
            latency.labels(method, route).observe(duration)
            log.info(json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(),
                                     severity="ERROR" if status >= 500 else "INFO",
                                     service="smartcampus", method=method, route=route,
                                     status=status, duration_ms=round(duration * 1000, 2),
                                     request_id=request_id)))
