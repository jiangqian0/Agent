# backend/app/db/session.py
"""Database connection and session management.

Uses PostgreSQL via asyncpg when DATABASE_URL is configured.
"""
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# ── Async PostgreSQL engine (when DATABASE_URL is configured) ──────────────────
_async_engine: Optional[AsyncEngine] = None
AsyncSessionLocal: Optional[async_sessionmaker] = None


def _init_engine() -> Optional[AsyncEngine]:
    """Create the async engine. Called once at import time."""
    global _async_engine, AsyncSessionLocal
    try:
        import asyncpg
        settings = get_settings()
        engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
        AsyncSessionLocal = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        _async_engine = engine
        logger.info("PostgreSQL async engine created.")
        return engine
    except Exception as e:
        logger.warning("PostgreSQL not available (%s).", e)
        return None


def is_db_available() -> bool:
    """Check if the database is configured and available."""
    return _async_engine is not None


class Base(DeclarativeBase):
    """Base for SQLAlchemy ORM models."""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency injection: get a DB session."""
    if AsyncSessionLocal is None:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=503,
            detail="数据库未配置，请检查 PostgreSQL 连接和 DATABASE_URL 环境变量",
        )
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """Context manager form of get_db()."""
    async for session in get_db():
        yield session


async def init_db() -> None:
    """Create all tables (PostgreSQL only)."""
    if _async_engine is None:
        logger.info("init_db skipped — no PostgreSQL engine.")
        return
    async with _async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """Dispose the engine pool."""
    if _async_engine is not None:
        await _async_engine.dispose()
        logger.info("PostgreSQL engine disposed.")


# ── Initialize engine at import time ──────────────────────────────────────────
_init_engine()

# ── 导入所有 ORM 模型，确保 Base.metadata 注册 ───────────────────────────────
try:
    from app.models import knowledge_orm  # noqa: F401
    from app.models.knowledge_orm import (
        KnowledgeBase, KBDocument, KBChunk, KBEmbedding,
    )
except Exception as e:
    logger.warning(f"知识库 ORM 模型导入失败: {e}")
