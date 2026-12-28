from typing import Literal, Optional
from pydantic import BaseModel, Field


class CompanyVerifyRequest(BaseModel):
    verified: bool = Field(default=True)


class UserBanRequest(BaseModel):
    banned: bool = Field(default=True)
    reason: Optional[str] = Field(default=None, max_length=255)


class JobStatusUpdateRequest(BaseModel):
    status: Literal["open", "closed", "scored", "banned"]
    reason: Optional[str] = Field(default=None, max_length=255)
