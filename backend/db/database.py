"""SQLAlchemy database connection and session lifecycle management."""

from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app_config import settings
from backend.core.logger import logger


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base class."""


connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create database tables if they do not exist and apply safe column migrations."""
    from backend.db import models  # noqa: F401 - register ORM models before create_all

    logger.info("Initializing SQLite database at %s", settings.DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    if settings.DATABASE_URL.startswith("sqlite"):
        with engine.begin() as conn:
            cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(students)")).fetchall()
            }
            if "password_hash" not in cols:
                conn.execute(text("ALTER TABLE students ADD COLUMN password_hash VARCHAR(255) DEFAULT ''"))
            if "auth_provider" not in cols:
                conn.execute(text("ALTER TABLE students ADD COLUMN auth_provider VARCHAR(32) DEFAULT 'local'"))
            if "avatar_url" not in cols:
                conn.execute(text("ALTER TABLE students ADD COLUMN avatar_url VARCHAR(500) DEFAULT ''"))
            if "role" not in cols:
                conn.execute(text("ALTER TABLE students ADD COLUMN role VARCHAR(32) DEFAULT 'student'"))


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
