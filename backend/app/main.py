from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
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
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", tags=["system"])
    def health() -> dict[str, str]:
        # Lightweight on purpose: the PWA calls it to wake the backend up.
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/api")
    app.include_router(org.router, prefix="/api")
    app.include_router(params.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(attachments.router, prefix="/api")
    app.include_router(jobs.router, prefix="/api")
    app.include_router(branding.router, prefix="/api")
    app.include_router(historical.router, prefix="/api")
    app.include_router(activity.router, prefix="/api")
    app.include_router(system.router, prefix="/api")
    return app


app = create_app()
