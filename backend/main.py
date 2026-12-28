from importlib import import_module
from pkgutil import iter_modules

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import psycopg

from . import routes, telemetry
from .attachments import lifespan
from .auth import router
from .database import DatabaseNotConfigured, connect

app = FastAPI(lifespan=lifespan)
app.add_middleware(telemetry.Traffic)
app.get("/health/live", include_in_schema=False)(telemetry.live)
app.get("/health/ready", include_in_schema=False)(telemetry.readiness)
app.get("/metrics", include_in_schema=False)(telemetry.metrics)
app.include_router(router)
for module in iter_modules(routes.__path__, routes.__name__ + "."):
    app.include_router(import_module(module.name).router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    if request.url.path == "/api/login":
        return JSONResponse(status_code=422, content={"detail": "E-mail ou mot de passe manquant ou invalide"})
    if request.url.path == "/api/admin/accounts" and request.method == "POST":
        return JSONResponse(status_code=422, content={"detail": "Vérifiez l’e-mail, le rôle et le mot de passe (12 à 1024 caractères)."})
    return await request_validation_exception_handler(request, error)


@app.get("/api/database-check")
def database_check():
    try:
        with connect() as connection:
            database_name = connection.execute("SELECT current_database()").fetchone()[0]
        return {
            "status": "success",
            "message": "Connexion à PostgreSQL réussie",
            "database": database_name,
        }
    except DatabaseNotConfigured:
        raise HTTPException(503, "La variable DATABASE_URL n'est pas définie") from None
    except psycopg.Error:
        raise HTTPException(503, "Connexion à PostgreSQL impossible") from None
