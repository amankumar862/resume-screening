from datetime import date, datetime
from sqlalchemy import Date, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models import Base, utcnow


def _iso(value) -> str | None:
    return value.isoformat() if value else None


class AgileMember(Base):
    """Someone on the Scrum team. Not a login: the team is usually smaller than the user list."""

    __tablename__ = "agile_member"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="developer", nullable=False)

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "role": self.role}


class Sprint(Base):
    """A timeboxed iteration. At most one sprint is active at a time."""

    __tablename__ = "agile_sprint"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    goal: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="planned", nullable=False, index=True)
    committed_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Frozen when the sprint ends, because unfinished items then leave the sprint.
    burndown: Mapped[list | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "goal": self.goal,
            "start_date": _iso(self.start_date),
            "end_date": _iso(self.end_date),
            "status": self.status,
            "committed_points": self.committed_points,
            "completed_points": self.completed_points,
            "burndown": self.burndown,
        }


class WorkItem(Base):
    """A product backlog item: user story, task, bug or spike."""

    __tablename__ = "agile_work_item"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    acceptance_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    type: Mapped[str] = mapped_column(String(16), default="story", nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="should", nullable=False)
    epic: Mapped[str | None] = mapped_column(String(80), nullable=True)
    points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="todo", nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sprint_id: Mapped[int | None] = mapped_column(
        ForeignKey("agile_sprint.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("agile_member.id", ondelete="SET NULL"), nullable=True
    )
    added_to_sprint_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "key": f"VS-{self.id}",
            "title": self.title,
            "description": self.description,
            "acceptance_criteria": self.acceptance_criteria,
            "type": self.type,
            "priority": self.priority,
            "epic": self.epic,
            "points": self.points,
            "status": self.status,
            "position": self.position,
            "sprint_id": self.sprint_id,
            "assignee_id": self.assignee_id,
        }


class Standup(Base):
    """One member's daily scrum note for one day of a sprint."""

    __tablename__ = "agile_standup"
    __table_args__ = (UniqueConstraint("sprint_id", "member_id", "day", name="uq_standup_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sprint_id: Mapped[int] = mapped_column(
        ForeignKey("agile_sprint.id", ondelete="CASCADE"), nullable=False, index=True
    )
    member_id: Mapped[int] = mapped_column(
        ForeignKey("agile_member.id", ondelete="CASCADE"), nullable=False
    )
    day: Mapped[date] = mapped_column(Date, nullable=False)
    yesterday: Mapped[str | None] = mapped_column(Text, nullable=True)
    today: Mapped[str] = mapped_column(Text, nullable=False)
    blockers: Mapped[str | None] = mapped_column(Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sprint_id": self.sprint_id,
            "member_id": self.member_id,
            "day": _iso(self.day),
            "yesterday": self.yesterday,
            "today": self.today,
            "blockers": self.blockers,
        }


class RetroNote(Base):
    """A retrospective note. Action notes can be turned into backlog items."""

    __tablename__ = "agile_retro_note"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sprint_id: Mapped[int] = mapped_column(
        ForeignKey("agile_sprint.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(16), nullable=False)  # well | improve | action
    text: Mapped[str] = mapped_column(Text, nullable=False)
    votes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("agile_work_item.id", ondelete="SET NULL"), nullable=True
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sprint_id": self.sprint_id,
            "category": self.category,
            "text": self.text,
            "votes": self.votes,
            "item_id": self.item_id,
        }
