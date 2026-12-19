"""
FastAPI application entry point for Animon Re-ID backend.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.models.database import Base, engine
from app.routes import health, model_debug, scan


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Pre-load DINOv2 and create tables on startup."""
    from app.core.classifier import _load_model
    import logging
    logger = logging.getLogger("animon")
    logger.info("Pre-loading DINOv2 model at startup...")
    _load_model()
    logger.info("DINOv2 loaded.")

    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Animon Re-ID API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API routes ────────────────────────────────────────────────────────────
app.include_router(health.router, prefix="/api/v1")
app.include_router(scan.router, prefix="/api/v1")
app.include_router(model_debug.router, prefix="/api/v1")

# ── Static frontend ───────────────────────────────────────────────────────
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
_has_frontend = frontend_dir.exists()
if _has_frontend:
    app.mount("/app", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


@app.get("/")
async def root():
    if _has_frontend:
        return RedirectResponse(url="/app/")
    return {"message": "Animon Re-ID API — visit /docs for the API docs."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)