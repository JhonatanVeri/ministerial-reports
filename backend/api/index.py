"""Vercel serverless entrypoint: exposes the FastAPI app.

If the real app cannot start (bad configuration, unreachable import), a tiny fallback app answers
every request with the error class only. The message can quote configuration values, so it goes to
the function logs and never to the visitor.

`app` is assigned at the top level on purpose: Vercel looks for it there to find the function.
"""

import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse


def _build() -> FastAPI:
    try:
        from app.main import create_app

        return create_app()
    except Exception as exc:  # noqa: BLE001 - we want to report any startup failure
        failed = FastAPI()
        logging.getLogger(__name__).exception("startup failed")
        error = type(exc).__name__

        @failed.get("/{path:path}")
        def startup_failed(path: str) -> JSONResponse:
            return JSONResponse({"status": "startup_failed", "error": error}, status_code=503)

        return failed


app = _build()
