from datetime import date
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, Field, StringConstraints, model_validator

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]
Epic = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Points = Literal[1, 2, 3, 5, 8, 13, 21]


class MemberRequest(BaseModel):
    name: Name
    role: Literal["product_owner", "scrum_master", "developer"] = "developer"


class ItemCreateRequest(BaseModel):
    title: Title
    description: Optional[LongText] = None
    acceptance_criteria: Optional[LongText] = None
    type: Literal["story", "task", "bug", "spike"] = "story"
    priority: Literal["must", "should", "could", "wont"] = "should"
    epic: Optional[Epic] = None
    points: Optional[Points] = None
    sprint_id: Optional[int] = None
    assignee_id: Optional[int] = None


class ItemUpdateRequest(BaseModel):
    """Partial update: only fields present in the request body change."""

    title: Title = ""
    description: Optional[LongText] = None
    acceptance_criteria: Optional[LongText] = None
    type: Literal["story", "task", "bug", "spike"] = "story"
    priority: Literal["must", "should", "could", "wont"] = "should"
    epic: Optional[Epic] = None
    points: Optional[Points] = None
    status: Literal["todo", "in_progress", "review", "done"] = "todo"
    sprint_id: Optional[int] = None
    assignee_id: Optional[int] = None


class ReorderRequest(BaseModel):
    ordered_ids: list[int] = Field(min_length=1, max_length=2000)


class SprintRequest(BaseModel):
    name: Name
    goal: Optional[LongText] = None
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _dates_in_order(self):
        if self.end_date <= self.start_date:
            raise ValueError("End date must be after the start date")
        return self


class SprintCompleteRequest(BaseModel):
    move_unfinished_to: Optional[int] = None


class StandupRequest(BaseModel):
    member_id: int
    yesterday: Optional[LongText] = None
    today: Body
    blockers: Optional[LongText] = None


class RetroRequest(BaseModel):
    sprint_id: int
    category: Literal["well", "improve", "action"]
    text: Body
