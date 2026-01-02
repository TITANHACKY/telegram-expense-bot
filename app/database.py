"""
Database configuration and session management
Uses SQLModel with async support
"""

from sqlmodel import SQLModel, create_engine, Session
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from typing import Generator

from app.config import settings

# Synchronous engine (for Alembic migrations)
engine = create_engine(
    settings.DATABASE_URL_SYNC,
    echo=False,  # Disable SQL query logging
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# Async engine (for application)
async_engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,  # Disable SQL query logging
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# Async session factory
async_session_maker = sessionmaker(
    async_engine, class_=AsyncSession, expire_on_commit=False
)


def create_db_and_tables():
    """
    Create all database tables
    Called on application startup
    """
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """
    Dependency for getting synchronous database session
    """
    with Session(engine) as session:
        yield session


async def get_async_session() -> Generator[AsyncSession, None, None]:
    """
    Dependency for getting async database session
    """
    async with async_session_maker() as session:
        yield session
