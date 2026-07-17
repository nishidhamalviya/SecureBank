"""
Database configuration for SecureBank.
Uses SQLAlchemy with PostgreSQL (falls back to SQLite for local/demo use).
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Default to SQLite for easy local demo; swap DATABASE_URL env var for Postgres in production
# e.g. postgresql://user:password@localhost:5432/securebank
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./securebank.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a DB session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
