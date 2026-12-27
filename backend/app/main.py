import logging
import os

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import (
    activity,
    attachments,
    auth,
    branding,
    historical,
    jobs,
    org,
    params,
    reports,
    system,
)
from app.api.deps import DbSession, require_notice
from app.core.config import get_settings
from app.schema_version import SCHEMA_VERSION


def check_production(settings) -> None:
    """A production deployment on development defaults loses e-mails and files without a word.

    It only reports them: stopping here would take the whole API down.
    """
    if os.environ.get("VERCEL_ENV") != "production":
        return
    wrong = [
        name
        for name, bad in (
            ("SECRET_KEY", settings.secret_key.startswith("dev-only")),
            ("DATABASE_URL", settings.database_url.startswith("sqlite")),
            ("EMAIL_BACKEND", settings.email_backend == "log"),
            ("STORAGE_BACKEND", settings.storage_backend == "memory"),
            ("FRONTEND_URL", not settings.frontend_url.startswith("https://")),
        )
        if bad
    ]
    if wrong:
        logging.getLogger("startup").error("Check these variables: %s", ", ".join(wrong))
    if len(settings.secret_key) < 32:
        logging.getLogger("startup").warning("SECRET_KEY is shorter than 32 characters")


def create_app() -> FastAPI:
    settings = get_settings()
    check_production(settings)
    insecure_key = settings.secret_key.startswith("dev-only")
    if insecure_key and not settings.database_url.startswith("sqlite"):
        raise RuntimeError("SECRET_KEY must be a strong random value outside local development")
    local = settings.database_url.startswith("sqlite")
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if local else None,
        redoc_url=None,
        openapi_url="/openapi.json" if local else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        # The API only serves data: never sniffed as another type, never kept by shared caches
        # (endpoints that choose their own caching, like the public login images, keep it).
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.get("/api/health", tags=["system"])
    def health() -> dict[str, str]:
        # Lightweight on purpose: the PWA calls it to wake the backend up.
        return {"status": "ok"}

    @app.get("/api/health/schema", tags=["system"], response_model=None)
    def schema_health(db: DbSession) -> dict[str, str] | JSONResponse:
        """200 when the database is on the migration this code expects, 503 when it is behind."""
        try:
            current = db.execute(text("select version_num from alembic_version")).scalar()
        except Exception:  # noqa: BLE001 - no table yet, or the database is not reachable
            db.rollback()
            current = None
        body = {"database": current or "none", "expected": SCHEMA_VERSION}
        if current != SCHEMA_VERSION:
            return JSONResponse({"schema": "outdated", **body}, status_code=503)
        return {"schema": "ok", **body}

    notice = [Depends(require_notice)]
    app.include_router(auth.router, prefix="/api")
    app.include_router(org.router, prefix="/api")
    app.include_router(params.router, prefix="/api")
    app.include_router(reports.router, prefix="/api", dependencies=notice)
    app.include_router(attachments.router, prefix="/api", dependencies=notice)
    app.include_router(jobs.router, prefix="/api")
    app.include_router(branding.router, prefix="/api")
    app.include_router(historical.router, prefix="/api", dependencies=notice)
    app.include_router(activity.router, prefix="/api")
    app.include_router(system.router, prefix="/api")
    return app


app = create_app()
