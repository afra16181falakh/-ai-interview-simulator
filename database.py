"""
Database configuration using SQLAlchemy + SQLite (swap URL for PostgreSQL in prod)
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Use SQLite for local dev; set DATABASE_URL env var to postgres:// for production
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./interview_simulator.db")

# connect_args only needed for SQLite (thread safety)
connect_args = {"check_same_thread": False} if "sqlite" in DATABASE_URL else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency: yields a DB session, closes on exit"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables defined in models"""
    from models import session_model  # noqa: F401 - registers models
    Base.metadata.create_all(bind=engine)
    print("✅ Database initialized")
