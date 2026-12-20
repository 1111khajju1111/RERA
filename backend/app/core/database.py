"""Database engine, session management, and pgvector capability detection & column sync."""

from __future__ import annotations

import logging
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base for all RERA Auditor AI models."""


settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

_pgvector_supported: bool | None = None
_pgvector_schema_synced: bool = False


def detect_pgvector_support(force_refresh: bool = False) -> bool:
    """Detect whether the connected PostgreSQL server supports pgvector and sync vector column."""
    global _pgvector_supported, _pgvector_schema_synced
    if _pgvector_supported is not None and not force_refresh:
        return _pgvector_supported

    dim = int(get_settings().embedding_dimension)
    try:
        with engine.begin() as conn:
            row = conn.execute(
                text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            ).fetchone()
            if row is not None:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                table_exists = conn.execute(
                    text("SELECT to_regclass('public.regulation_chunks')")
                ).scalar()
                if table_exists is not None and not _pgvector_schema_synced:
                    conn.execute(
                        text(
                            f"ALTER TABLE regulation_chunks ADD COLUMN IF NOT EXISTS embedding_pgvector vector({dim})"
                        )
                    )
                    conn.execute(
                        text(
                            "CREATE INDEX IF NOT EXISTS ix_regulation_chunks_pgvector "
                            "ON regulation_chunks USING hnsw (embedding_pgvector vector_cosine_ops)"
                        )
                    )
                    _pgvector_schema_synced = True
                _pgvector_supported = True
                logger.info("pgvector extension is enabled and active (dim=%s).", dim)
            else:
                _pgvector_supported = False
                logger.warning("pgvector extension not available on PostgreSQL server; using JSONB vector fallback.")
    except Exception as exc:
        _pgvector_supported = False
        logger.warning("Could not enable pgvector extension (%s); using JSONB vector fallback.", exc)

    return _pgvector_supported


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
