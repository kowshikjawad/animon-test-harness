"""
FastAPI application entry point for Animon GO backend.

One Python codebase serves inference and game backend (per PRD §4).
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.models.database import Base, engine
from app.routes import health


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables on startup if they don't exist (dev convenience)."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Animon GO API",
    version="0.1.0",
    lifespan=lifespan,
)

# ── Routes ────────────────────────────────────────────────────────────────
app.include_router(health.router, prefix="/api/v1")


# ── Run directly (for local dev) ─────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)