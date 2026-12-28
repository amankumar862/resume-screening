from typing import List, Optional
from pydantic import BaseModel, Field


class ParsedResumeSchema(BaseModel):
    """Strict JSON schema returned by the LLM parser for sanitized resume text."""

    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    college: Optional[str] = Field(default=None, max_length=255)
    passout_year: Optional[int] = Field(default=None, ge=1990, le=2040)
    programming_languages: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    experience_years: float = Field(default=0.0, ge=0.0, le=60.0)
    project_github_urls: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    resume_formatted_text: str = Field(default="")


class CandidateProfileUpdateRequest(BaseModel):
    # Academic & technical fields (stored in CandidateProfile)
    usn: Optional[str] = Field(default=None, max_length=64)
    college: Optional[str] = Field(default=None, max_length=255)
    department: Optional[str] = Field(default=None, max_length=128)
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    passout_year: Optional[int] = Field(default=None, ge=1990, le=2040)
    experience_years: Optional[float] = Field(default=None, ge=0.0, le=60.0)
    skills: Optional[List[str]] = None
    programming_languages: Optional[List[str]] = None
    achievements: Optional[List[str]] = None
    resume_summary: Optional[str] = None
    default_resume_id: Optional[int] = None

    # Isolated PII fields (stored only in PIIVault)
    name: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=64)
    email: Optional[str] = Field(default=None, max_length=255)
    github_url: Optional[str] = Field(default=None, max_length=512)
    linkedin_url: Optional[str] = Field(default=None, max_length=512)


class ApplyJobRequest(BaseModel):
    resume_id: Optional[int] = None
