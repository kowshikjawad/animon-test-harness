"""
FastAPI application entry point for Animon GO backend.

One Python codebase serves inference and game backend (per PRD §4).
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.models.database import Base, engine
from app.routes import health, player, scan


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

# ── CORS (allow the frontend to call the API on a different port) ─────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API routes (must be registered before the static mount) ───────────────
app.include_router(health.router, prefix="/api/v1")
app.include_router(player.router, prefix="/api/v1")
app.include_router(scan.router, prefix="/api/v1")

# ── Static frontend ───────────────────────────────────────────────────────
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    # Mount at /app so API routes at /api/v1/* take priority
    app.mount("/app", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


@app.get("/")
async def root():
    """Redirect to the frontend."""
    return RedirectResponse(url="/app/")


# ── Run directly (for local dev) ─────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)