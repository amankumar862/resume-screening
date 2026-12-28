from datetime import datetime, timezone
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base."""
    pass


def utcnow() -> datetime:
    """Return timezone-naive UTC datetime for consistent SQLite/Postgres storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


from models.user import User
from models.candidate import CandidateProfile, PIIVault, Document
from models.company import CompanyProfile, ContactPersonDetails
from models.faculty import FacultyProfile
from models.job import JobPosting
from models.application import Application, ApplicationScore
from models.admin import BulkImportJob, AuditLog
from models.agile import AgileMember, RetroNote, Sprint, Standup, WorkItem

__all__ = [
    "Base",
    "utcnow",
    "User",
    "CandidateProfile",
    "PIIVault",
    "Document",
    "CompanyProfile",
    "ContactPersonDetails",
    "FacultyProfile",
    "JobPosting",
    "Application",
    "ApplicationScore",
    "BulkImportJob",
    "AuditLog",
    "AgileMember",
    "RetroNote",
    "Sprint",
    "Standup",
    "WorkItem",
]
