"""
Database Connection and Session Management.

Provides SQLAlchemy engine, session factory, and declarative base
for ORM models with PostgreSQL + pgvector.
"""

from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.core.config import settings


# =============================================================================
# SQLAlchemy Engine Configuration
# =============================================================================
# Using sync driver (psycopg2) for compatibility with Temporal activities.
# pool_pre_ping: Validates connections before checkout to handle stale connections
# pool_recycle: Prevents connections from becoming stale
# =============================================================================
engine = create_engine(
    settings.DB_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    pool_size=20,
    max_overflow=30,
    echo=False,  # Set to True for SQL query logging during development
)

# Session factory
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """
    Declarative base class for all ORM models.
    
    All models inherit from this class to gain SQLAlchemy ORM capabilities.
    """
    pass


def get_db() -> Generator[Session, None, None]:
    """
    Dependency injection for database sessions.
    
    Usage (FastAPI):
        @app.get("/items")
        def get_items(db: Session = Depends(get_db)):
            return db.query(Item).all()
    
    Yields:
        Session: SQLAlchemy database session
        
    Note:
        Session is automatically closed after the request completes.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_session() -> Session:
    """
    Get a new database session (for non-FastAPI contexts).
    
    Returns:
        Session: SQLAlchemy database session
        
    Note:
        Caller is responsible for closing the session.
    """
    return SessionLocal()
