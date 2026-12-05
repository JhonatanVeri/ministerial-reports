"""Vercel serverless entrypoint: exposes the FastAPI app.

If the real app cannot start (bad configuration, unreachable import), a tiny fallback app answers
/api/health with the error class and message so the deployment can be diagnosed from the browser.
Secrets are never included: only the exception type and message are shown.
"""

try:
    from app.main import create_app

    app = create_app()
except Exception as exc:  # noqa: BLE001 - we want to report any startup failure
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse

    app = FastAPI()
    _error = f"{type(exc).__name__}: {str(exc)[:300]}"

    @app.get("/{path:path}")
    def startup_failed(path: str) -> JSONResponse:
        return JSONResponse({"status": "startup_failed", "error": _error}, status_code=503)
