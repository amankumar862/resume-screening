from datetime import datetime
from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models import Base, utcnow


class JobPosting(Base):
    """Job posting with deterministic hard eligibility criteria and target skill metadata."""

    __tablename__ = "job_posting"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(255), nullable=False)
    requirement: Mapped[str] = mapped_column(Text, nullable=False)
    target_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    parsed_jd: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    min_cgpa: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    allowed_grad_years: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    min_exp_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ctc: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_on: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    valid_till: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)  # open | closed | scored | banned
    scoring_locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    scoring_lock_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    scoring_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scoring_next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    scoring_last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    company = relationship("CompanyProfile", back_populates="jobs")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")

    def to_dict(self, include_company: bool = True) -> dict:
        data = {
            "id": self.id,
            "company_id": self.company_id,
            "role": self.role,
            "requirement": self.requirement,
            "target_skills": self.target_skills or [],
            "parsed_jd": self.parsed_jd,
            "min_cgpa": self.min_cgpa,
            "cgpa_cut_off": self.min_cgpa,
            "allowed_grad_years": self.allowed_grad_years or [],
            "min_exp_years": self.min_exp_years,
            "experience": self.min_exp_years,
            "location": self.location,
            "ctc": self.ctc,
            "created_on": self.created_on.isoformat() if self.created_on else None,
            "valid_till": self.valid_till.isoformat() if self.valid_till else None,
            "status": self.status,
        }
        if include_company and self.company:
            data["company_name"] = self.company.company_name
            data["company_location"] = self.company.location
            data["company_type"] = self.company.company_type
            data["company_verified"] = self.company.verified
        return data
