"""Vercel serverless entrypoint: exposes the FastAPI app."""

from app.main import create_app

app = create_app()
