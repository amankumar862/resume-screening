from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models import Base, utcnow


class CandidateProfile(Base):
    """Sanitized, structured candidate profile used for deterministic SQL gating."""

    __tablename__ = "candidate"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("login.id", ondelete="CASCADE"), unique=True, nullable=False)
    usn: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    college: Mapped[str | None] = mapped_column(String(255), nullable=True)
    department: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    semester: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    cgpa: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    passout_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    experience_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    programming_languages: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    achievements: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    resume_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_resume_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    job_apply_banned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    job_ban_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    job_banned_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    job_banned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="candidate_profile")
    pii_vault = relationship(
        "PIIVault", back_populates="candidate", uselist=False, cascade="all, delete-orphan"
    )
    documents = relationship("Document", back_populates="candidate", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="candidate", cascade="all, delete-orphan")

    def to_dict(self, include_pii: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "usn": self.usn,
            "college": self.college,
            "department": self.department,
            "semester": self.semester,
            "cgpa": self.cgpa,
            "passout_year": self.passout_year,
            "experience_years": self.experience_years,
            "skills": self.skills or [],
            "programming_languages": self.programming_languages or [],
            "achievements": self.achievements or [],
            "resume_summary": self.resume_summary,
            "default_resume_id": self.default_resume_id,
            "job_apply_banned": self.job_apply_banned,
            "job_ban_reason": self.job_ban_reason,
            "job_banned_by": self.job_banned_by,
            "job_banned_at": self.job_banned_at.isoformat() if self.job_banned_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_pii and self.pii_vault:
            data["pii"] = self.pii_vault.to_dict()
        return data


class PIIVault(Base):
    """Isolated PII & contact/URL vault never forwarded to LLM or embedding APIs."""

    __tablename__ = "pii_vault"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(128), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    github_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    other_urls: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    candidate = relationship("CandidateProfile", back_populates="pii_vault")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "candidate_id": self.candidate_id,
            "name": self.name,
            "phone": self.phone,
            "email": self.email,
            "github_url": self.github_url,
            "linkedin_url": self.linkedin_url,
            "other_urls": self.other_urls or [],
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Document(Base):
    """Uploaded resume document with extracted, sanitized, parsed, and GitHub-verified artifacts."""

    __tablename__ = "document"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    blob_file: Mapped[str] = mapped_column(String(512), nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    sanitized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    github_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    candidate = relationship("CandidateProfile", back_populates="documents")

    def to_dict(self, include_raw_text: bool = False) -> dict:
        data = {
            "id": self.id,
            "candidate_id": self.candidate_id,
            "file_name": self.file_name,
            "sanitized_text": self.sanitized_text,
            "parsed_data": self.parsed_data,
            "github_data": self.github_data,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_raw_text:
            data["extracted_text"] = self.extracted_text
            data["blob_file"] = self.blob_file
        return data
