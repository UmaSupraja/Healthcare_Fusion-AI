"""
FastAPI Application Entry Point (Phase 11).

Run locally on Windows PowerShell:
  uvicorn backend.main:app --reload --port 8000
Swagger UI docs:
  http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import router
from backend.config import get_settings


def create_app():
    settings = get_settings()
    allowed_origins = [origin.strip() for origin in settings["allowed_origins"].split(",") if origin.strip()]

    app = FastAPI(
        title="Multi-Specialty Healthcare AI Assistant API",
        description="Agentic RAG Healthcare Assistant across 15 medical departments and 20 modules.",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Session-ID", "X-Session-Token"],
    )

    app.include_router(router)
    return app


app = create_app()
