from typing import List, Optional
from pydantic import BaseModel, Field


class FacultyProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)
    employee_id: Optional[str] = Field(default=None, max_length=64)
    college: Optional[str] = Field(default=None, max_length=255)
    department: Optional[str] = Field(default=None, max_length=128)
    designation: Optional[str] = Field(default=None, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=64)


class BulkApplyRequest(BaseModel):
    student_ids: Optional[List[int]] = None
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    skip_ineligible: bool = Field(default=False)


class StudentJobBanRequest(BaseModel):
    banned: bool = Field(default=True)
    reason: Optional[str] = Field(default=None, max_length=255)


class StudentSemesterUpdateRequest(BaseModel):
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    department: Optional[str] = Field(default=None, max_length=128)
