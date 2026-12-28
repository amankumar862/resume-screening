from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models import Base, utcnow


class ContactPersonDetails(Base):
    """Recruiter/HR contact person linked to a company profile."""

    __tablename__ = "contact_person_details"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(128), nullable=True)

    company = relationship("CompanyProfile", back_populates="contact_person", uselist=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "designation": self.designation,
        }


class CompanyProfile(Base):
    """Company account profile."""

    __tablename__ = "company"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("login.id", ondelete="CASCADE"), unique=True, nullable=False)
    contact_person_id: Mapped[int | None] = mapped_column(
        ForeignKey("contact_person_details.id", ondelete="SET NULL"), nullable=True
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company_type: Mapped[str | None] = mapped_column(String(64), nullable=True)  # startup | mnc | enterprise
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="company_profile")
    contact_person = relationship("ContactPersonDetails", back_populates="company")
    jobs = relationship("JobPosting", back_populates="company", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "contact_person_id": self.contact_person_id,
            "company_name": self.company_name,
            "website_url": self.website_url,
            "location": self.location,
            "company_type": self.company_type,
            "description": self.description,
            "verified": self.verified,
            "contact_person": self.contact_person.to_dict() if self.contact_person else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
