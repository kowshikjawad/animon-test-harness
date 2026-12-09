"""Health check endpoint."""

from fastapi import APIRouter

from app.schemas.animon import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health():
    """Return service health status."""
    return HealthResponse()