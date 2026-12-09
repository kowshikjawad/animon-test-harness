"""
Database engine and session configuration.

Uses SQLite for local development. Swap DATABASE_URL for PostgreSQL in production.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Default to SQLite for local dev; override via env var for production/staging.
DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "sqlite:///./animon.db",
)

engine = create_engine(
    DATABASE_URL,
    echo=False,                      # set to True for SQL debug logging
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency that yields a DB session and closes it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()