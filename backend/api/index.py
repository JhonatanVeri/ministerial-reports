"""Vercel serverless entrypoint: exposes the FastAPI app.

If the real app cannot start (bad configuration, unreachable import), a tiny fallback app answers
every request with the error class and message so the deployment can be diagnosed from the browser.
Secrets are never included: only the exception type and message are shown.

`app` is assigned at the top level on purpose: Vercel finds Python functions by looking for it there.
"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse


def _build() -> FastAPI:
    try:
        from app.main import create_app

        return create_app()
    except Exception as exc:  # noqa: BLE001 - we want to report any startup failure
        failed = FastAPI()
        error = f"{type(exc).__name__}: {str(exc)[:300]}"

        @failed.get("/{path:path}")
        def startup_failed(path: str) -> JSONResponse:
            return JSONResponse({"status": "startup_failed", "error": error}, status_code=503)

        return failed


app = _build()
