from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models import Base, utcnow


class Application(Base):
    """Candidate application to a job posting with deterministic eligibility decision."""

    __tablename__ = "application"
    __table_args__ = (UniqueConstraint("candidate_id", "job_id", name="uq_candidate_job"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[int] = mapped_column(
        ForeignKey("job_posting.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("document.id", ondelete="SET NULL"), nullable=True
    )
    applied_on: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    ineligible_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="applied", nullable=False, index=True
    )  # applied | shortlisted | interview | rejected | hired
    profile_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    applied_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("login.id", ondelete="SET NULL"), nullable=True
    )
    applied_by_role: Mapped[str | None] = mapped_column(String(32), nullable=True)

    candidate = relationship("CandidateProfile", back_populates="applications")
    job = relationship("JobPosting", back_populates="applications")
    resume = relationship("Document")
    score = relationship(
        "ApplicationScore", back_populates="application", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def status_bucket(self) -> str:
        if self.status == "hired":
            return "hired"
        if self.status == "rejected":
            return "rejected"
        return "in_progress"

    def to_dict(self, include_candidate: bool = False, include_job: bool = False, include_pii: bool = False) -> dict:
        data = {
            "id": self.id,
            "candidate_id": self.candidate_id,
            "job_id": self.job_id,
            "resume_id": self.resume_id,
            "applied_on": self.applied_on.isoformat() if self.applied_on else None,
            "eligible": self.eligible,
            "ineligible_reason": self.ineligible_reason,
            "status": self.status,
            "status_bucket": self.status_bucket,
            "applied_by_user_id": self.applied_by_user_id,
            "applied_by_role": self.applied_by_role or "candidate",
            "score": self.score.to_dict() if self.score else None,
        }
        if include_candidate and self.candidate:
            snapshot_candidate = (self.profile_snapshot or {}).get("candidate")
            if snapshot_candidate:
                candidate_data = dict(snapshot_candidate)
                pii = candidate_data.pop("pii", None)
                if include_pii:
                    candidate_data["pii"] = pii or {}
                data["candidate"] = candidate_data
            else:
                data["candidate"] = self.candidate.to_dict(include_pii=include_pii)
        if include_job and self.job:
            data["job"] = self.job.to_dict(include_company=True)
        return data


class ApplicationScore(Base):
    """Auditable breakdown of BM25, Cosine similarity, GitHub verification, and Hybrid score."""

    __tablename__ = "application_scoring"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("application.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    bm25_raw: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cosine_raw: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bm25_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cosine_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    hybrid_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, index=True)
    matched_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    github_evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    eligibility_audit: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    application = relationship("Application", back_populates="score")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "application_id": self.application_id,
            "bm25_raw": round(self.bm25_raw, 4),
            "cosine_raw": round(self.cosine_raw, 4),
            "bm25_score": round(self.bm25_score, 4),
            "cosine_score": round(self.cosine_score, 4),
            "hybrid_score": round(self.hybrid_score, 4),
            "matched_skills": self.matched_skills or [],
            "github_evidence": self.github_evidence or {},
            "eligibility_audit": self.eligibility_audit or {},
            "scored_at": self.scored_at.isoformat() if self.scored_at else None,
        }
