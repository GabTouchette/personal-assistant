"""Slim persistence layer for cross-run dedup.

Two tables:
  - Company: target companies (seeded or discovered) — so a company is surfaced
    as a "watch" entry once, and we can rotate opening-checks over time.
  - Job: open roles found at those companies — so the same posting isn't surfaced
    in two different digests.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from personal_assistant.config import settings


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(256), unique=True, nullable=False, index=True)
    website = Column(String(512))
    location = Column(String(256))
    industry = Column(String(256))
    sub_domain = Column(String(256))
    why_fit = Column(Text)
    careers_url = Column(String(1024))
    source = Column(String(16), default="discovered")  # "seed" | "discovered"
    active = Column(Boolean, default=True)

    first_seen_at = Column(DateTime, default=datetime.utcnow)
    last_checked_at = Column(DateTime)   # last time openings were checked
    watch_surfaced_at = Column(DateTime)  # when included as a "watch" entry in a digest


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Dedup key — the posting URL (or "<company>:<title>" fallback)
    external_id = Column(String(512), unique=True, nullable=False, index=True)
    source = Column(String(32), default="careers")

    company_id = Column(Integer, ForeignKey("companies.id"), nullable=True, index=True)

    # Posting details
    title = Column(String(256), nullable=False)
    company = Column(String(256))
    location = Column(String(256))
    salary_text = Column(String(256))
    salary_min = Column(Integer)
    salary_max = Column(Integer)
    description = Column(Text)
    job_url = Column(String(1024))
    is_remote = Column(Boolean, default=False)
    posted_at = Column(DateTime)

    # Analysis
    relevance_score = Column(Integer)
    tech_stack = Column(Text)  # JSON list
    summary = Column(Text)

    # Lifecycle
    discovered_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)  # set when included in a sent digest


# Engine & session factory
engine = create_engine(settings.database_url, echo=False)


def init_db() -> None:
    """Create all tables (safe to re-run)."""
    Base.metadata.create_all(engine)


def get_session() -> Session:
    """Return a new database session."""
    return sessionmaker(bind=engine)()
