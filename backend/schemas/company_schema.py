from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class ParsedJobSchema(BaseModel):
    """Strict JSON schema for structured JD extraction."""

    role: Optional[str] = Field(default=None, max_length=255)
    min_cgpa: float = Field(default=0.0, ge=0.0, le=10.0)
    allowed_grad_years: List[int] = Field(default_factory=list)
    min_exp_years: float = Field(default=0.0, ge=0.0, le=50.0)
    target_skills: List[str] = Field(default_factory=list)
    role_summary: str = Field(default="")


class ContactPersonSchema(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=64)
    designation: Optional[str] = Field(default=None, max_length=128)


class CompanyProfileUpdateRequest(BaseModel):
    company_name: str = Field(min_length=1, max_length=255)
    website_url: Optional[str] = Field(default=None, max_length=512)
    location: Optional[str] = Field(default=None, max_length=255)
    company_type: Optional[str] = Field(default=None, max_length=64)
    description: Optional[str] = None
    contact_person: Optional[ContactPersonSchema] = None


class JobCreateRequest(BaseModel):
    role: str = Field(min_length=2, max_length=255)
    requirement: str = Field(min_length=10)
    target_skills: List[str] = Field(default_factory=list)
    min_cgpa: float = Field(default=0.0, ge=0.0, le=10.0)
    allowed_grad_years: List[int] = Field(default_factory=list)
    min_exp_years: float = Field(default=0.0, ge=0.0, le=50.0)
    location: Optional[str] = Field(default=None, max_length=255)
    ctc: Optional[str] = Field(default=None, max_length=128)
    valid_till: Optional[datetime] = None


class JobUpdateRequest(BaseModel):
    role: Optional[str] = Field(default=None, min_length=2, max_length=255)
    requirement: Optional[str] = Field(default=None, min_length=10)
    target_skills: Optional[List[str]] = None
    min_cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    allowed_grad_years: Optional[List[int]] = None
    min_exp_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    location: Optional[str] = Field(default=None, max_length=255)
    ctc: Optional[str] = Field(default=None, max_length=128)
    valid_till: Optional[datetime] = None
    status: Optional[Literal["open", "closed", "scored", "banned"]] = None


class ApplicationStatusUpdateRequest(BaseModel):
    status: Literal["applied", "shortlisted", "interview", "rejected", "hired"]
