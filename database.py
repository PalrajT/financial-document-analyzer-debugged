"""
database.py — Bonus: SQLAlchemy database integration
─────────────────────────────────────────────────────
Stores every analysis request and its result so that:
  • Results can be retrieved later without re-running the crew.
  • Usage statistics (processing time, query patterns) can be tracked.
  • A full audit trail of every document analysed is maintained.

Default backend: SQLite (zero-config, file-based).
Production: set DATABASE_URL to a PostgreSQL/MySQL connection string.
"""

import uuid
import os
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# ── Connection setup ────────────────────────────────────────────────────────
DATABASE_URL: str = os.environ.get(
    "DATABASE_URL", "sqlite:///./financial_analyzer.db"
)

# SQLite requires check_same_thread=False for use with FastAPI/threading.
# Other drivers don't need it, so we add it conditionally.
connect_args = {"check_same_thread": False} if "sqlite" in DATABASE_URL else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ── ORM models ───────────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


class AnalysisResult(Base):
    """Persists the result of every financial document analysis run."""

    __tablename__ = "analysis_results"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    query = Column(Text, nullable=False)
    filename = Column(String(255), nullable=True)
    analysis = Column(Text, nullable=False)
    status = Column(String(50), default="completed")
    created_at = Column(DateTime, default=datetime.utcnow)
    processing_time_seconds = Column(Float, nullable=True)

    def __repr__(self) -> str:
        return (
            f"<AnalysisResult id={self.id!r} status={self.status!r} "
            f"created_at={self.created_at!r}>"
        )

    def to_dict(self) -> dict:
        """Serialise the record to a plain dict (JSON-safe)."""
        return {
            "id": self.id,
            "query": self.query,
            "filename": self.filename,
            "analysis": self.analysis,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "processing_time_seconds": self.processing_time_seconds,
        }


# ── Helpers ──────────────────────────────────────────────────────────────────

def create_tables() -> None:
    """Create all tables that do not yet exist in the database."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency that yields a database session per request."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def save_result(
    db: Session,
    *,
    query: str,
    filename: str | None,
    analysis: str,
    processing_time: float | None = None,
    status: str = "completed",
) -> AnalysisResult:
    """Persist an analysis result and return the saved ORM object."""
    record = AnalysisResult(
        query=query,
        filename=filename,
        analysis=analysis,
        status=status,
        processing_time_seconds=processing_time,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_result(db: Session, result_id: str) -> AnalysisResult | None:
    """Fetch a single result by its UUID."""
    return db.query(AnalysisResult).filter(AnalysisResult.id == result_id).first()


def list_results(db: Session, limit: int = 50) -> list[AnalysisResult]:
    """Return the most recent `limit` analysis results."""
    return (
        db.query(AnalysisResult)
        .order_by(AnalysisResult.created_at.desc())
        .limit(limit)
        .all()
    )


# ── Auto-create tables when this module is imported ──────────────────────────
create_tables()
