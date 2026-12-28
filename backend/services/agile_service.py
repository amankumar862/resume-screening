"""Scrum workspace: product backlog, sprints, daily scrum, retrospectives and burndown.

Every mutation returns the full workspace. It is small (one team), and it keeps the
board, backlog and charts from drifting apart in the browser.
"""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func

from middleware.error_handler import AppError, ConflictError, NotFoundError
from models import AgileMember, AuditLog, RetroNote, Sprint, Standup, WorkItem, utcnow
from providers.db_provider import get_session

# Open work recorded in plan.md ("Remaining Issues") plus one finding from reviewing the
# repository. Deliberately without story points: estimating is the team's job.
PROJECT_BACKLOG = [
    ("bug", "must", "Privacy", "Remove real resumes and the database from the public repository",
     "backend/uploads and the .db files are committed, which exposes names, phone numbers and password hashes.",
     "Files are untracked and ignored\nFiles are purged from Git history\nEvery affected password is reset"),
    ("task", "must", "Security", "Replace development secrets and set a PII vault key",
     "The app falls back to published development keys, and phone and email are stored unencrypted without PII_VAULT_KEY.",
     "App refuses to start in production with default secrets\nPhone and email are encrypted at rest"),
    ("task", "must", "Quality", "Test every role's workflow in a real browser",
     "Backend tests and the build pass, but no browser-level test covers the four portals.",
     "Candidate, company, faculty and admin flows are covered\nResume upload and preview are covered"),
    ("story", "should", "Administration", "As an admin, I can ban or unban a company from the company list",
     "The API already supports this. The company list only shows the state.",
     "Ban asks for a reason\nThe badge updates without a reload\nThe action appears in the audit log"),
    ("task", "should", "Deployment", "Serve the app over HTTPS behind a reverse proxy",
     "Startup currently uses the Flask development server.",
     "A production WSGI server runs the API\nHTTP redirects to HTTPS"),
    ("task", "should", "Deployment", "Back up and restore the database and resumes",
     None, "A restore has been rehearsed on a clean machine"),
    ("story", "should", "Privacy", "As a student, I know how long my resume is kept and who can open it",
     None, "Retention period is agreed with the college\nPolicy is linked from the profile page"),
    ("task", "could", "Deployment", "Validate migrations on PostgreSQL",
     "The lightweight upgrade statements have only been verified on SQLite.",
     "An existing database upgrades with no lost rows"),
    ("task", "could", "Deployment", "Keep uploaded resumes in durable shared storage",
     "Resumes are stored on the local disk of one machine.", "A resume opens from a second app instance"),
    ("spike", "could", "Scoring", "Move expired-job scoring out of the web process",
     "The scheduler is a background thread inside Flask.",
     "Options are compared\nRecommendation includes monitoring and alerts"),
]


def _get(session, model, entity_id: int, label: str):
    entity = session.get(model, entity_id)
    if not entity:
        raise NotFoundError(f"{label} not found")
    return entity


def _local_day(moment: datetime) -> date:
    """Stored times are naive UTC. Charts and standups follow the server's local day."""
    return moment.replace(tzinfo=timezone.utc).astimezone().date()


def _sprint_items(session, sprint_id: int) -> list[WorkItem]:
    return session.query(WorkItem).filter_by(sprint_id=sprint_id).all()


def build_burndown(sprint: Sprint, items: list[WorkItem], today: date) -> list[dict]:
    """Points left at the end of each day, against a straight line to zero.

    Future days have remaining=None. Work added mid-sprint raises the line on the day it was added.
    """
    length = (sprint.end_date - sprint.start_date).days + 1
    last_day = max(sprint.end_date, today)
    series = [{"day": None, "remaining": sprint.committed_points, "ideal": float(sprint.committed_points)}]
    for offset in range((last_day - sprint.start_date).days + 1):
        day = sprint.start_date + timedelta(days=offset)
        remaining = None
        if day <= today:
            remaining = sum(
                item.points or 0
                for item in items
                if item.added_to_sprint_at
                and _local_day(item.added_to_sprint_at) <= day
                and not (item.completed_at and _local_day(item.completed_at) <= day)
            )
        ideal = max(0.0, sprint.committed_points * (1 - (offset + 1) / length))
        series.append({"day": day.isoformat(), "remaining": remaining, "ideal": round(ideal, 2)})
    return series


def _workspace(session) -> dict:
    session.flush()
    today = _local_day(utcnow())
    items = session.query(WorkItem).order_by(WorkItem.position, WorkItem.id).all()
    sprints = []
    for sprint in session.query(Sprint).order_by(Sprint.start_date, Sprint.id):
        data = sprint.to_dict()
        if sprint.status == "active":
            data["burndown"] = build_burndown(sprint, [i for i in items if i.sprint_id == sprint.id], today)
        sprints.append(data)
    return {
        "today": today.isoformat(),
        "members": [m.to_dict() for m in session.query(AgileMember).order_by(AgileMember.name)],
        "sprints": sprints,
        "items": [i.to_dict() for i in items],
        "standups": [s.to_dict() for s in session.query(Standup).order_by(Standup.day.desc(), Standup.id)],
        "retro": [r.to_dict() for r in session.query(RetroNote).order_by(RetroNote.votes.desc(), RetroNote.id)],
    }


def get_workspace() -> dict:
    with get_session() as session:
        return _workspace(session)


def _next_position(session) -> int:
    return (session.query(func.max(WorkItem.position)).scalar() or 0) + 1


# ---- Team ----

def add_member(payload) -> dict:
    with get_session() as session:
        if session.query(AgileMember).filter(func.lower(AgileMember.name) == payload.name.lower()).first():
            raise ConflictError(f"{payload.name} is already on the team")
        session.add(AgileMember(name=payload.name, role=payload.role))
        return _workspace(session)


def remove_member(member_id: int) -> dict:
    with get_session() as session:
        session.delete(_get(session, AgileMember, member_id, "Team member"))
        session.flush()
        session.expire_all()
        return _workspace(session)


# ---- Backlog ----

def _place_in_sprint(session, item: WorkItem, sprint_id: int | None) -> None:
    if item.sprint_id == sprint_id:
        return
    if item.sprint_id:
        current = session.get(Sprint, item.sprint_id)
        if current and current.status == "completed":
            raise ConflictError("This item belongs to a completed sprint and can't be moved")
    if sprint_id is not None:
        target = _get(session, Sprint, sprint_id, "Sprint")
        if target.status == "completed":
            raise ConflictError("A completed sprint can't take new work")
        if target.status == "active" and not item.points:
            raise AppError("Estimate this item before adding it to the running sprint")
    item.sprint_id = sprint_id
    item.added_to_sprint_at = utcnow() if sprint_id is not None else None
    item.status = "todo"
    item.completed_at = None


def create_item(payload) -> dict:
    data = payload.model_dump()
    sprint_id = data.pop("sprint_id")
    with get_session() as session:
        if data["assignee_id"] is not None:
            _get(session, AgileMember, data["assignee_id"], "Team member")
        item = WorkItem(**data, position=_next_position(session))
        session.add(item)
        session.flush()
        _place_in_sprint(session, item, sprint_id)
        return _workspace(session)


def update_item(item_id: int, payload) -> dict:
    changes = payload.model_dump(exclude_unset=True)
    with get_session() as session:
        item = _get(session, WorkItem, item_id, "Backlog item")
        sprint = session.get(Sprint, item.sprint_id) if item.sprint_id else None
        if sprint and sprint.status == "completed" and {"points", "status"} & changes.keys():
            raise ConflictError("Points and status are locked once a sprint is completed")
        if changes.get("assignee_id") is not None:
            _get(session, AgileMember, changes["assignee_id"], "Team member")

        status = changes.pop("status", None)
        moves = "sprint_id" in changes
        sprint_id = changes.pop("sprint_id", None)
        for field, value in changes.items():
            setattr(item, field, value)
        if moves:
            _place_in_sprint(session, item, sprint_id)
            sprint = session.get(Sprint, item.sprint_id) if item.sprint_id else None
        if sprint and sprint.status == "active" and not item.points:
            raise AppError("Items in the running sprint need an estimate")
        if status and status != item.status:
            if not sprint or sprint.status != "active":
                raise ConflictError("Start the sprint before moving its items across the board")
            item.status = status
            item.completed_at = utcnow() if status == "done" else None
        return _workspace(session)


def delete_item(item_id: int) -> dict:
    with get_session() as session:
        item = _get(session, WorkItem, item_id, "Backlog item")
        sprint = session.get(Sprint, item.sprint_id) if item.sprint_id else None
        if sprint and sprint.status == "completed":
            raise ConflictError("Items from a completed sprint are kept for the record")
        session.delete(item)
        session.flush()
        session.expire_all()
        return _workspace(session)


def reorder_items(ordered_ids: list[int]) -> dict:
    """Reorder the listed items among the positions they already hold."""
    if len(set(ordered_ids)) != len(ordered_ids):
        raise AppError("The same item appears twice in the new order")
    with get_session() as session:
        found = {i.id: i for i in session.query(WorkItem).filter(WorkItem.id.in_(ordered_ids))}
        if len(found) != len(ordered_ids):
            raise ConflictError("The backlog changed while you were reordering. Reload and try again.")
        slots = sorted(item.position for item in found.values())
        for slot, item_id in zip(slots, ordered_ids):
            found[item_id].position = slot
        return _workspace(session)


def import_project_backlog() -> dict:
    with get_session() as session:
        if session.query(WorkItem).first():
            raise ConflictError("The backlog already has items")
        for position, (kind, priority, epic, title, description, criteria) in enumerate(PROJECT_BACKLOG, 1):
            session.add(WorkItem(
                type=kind, priority=priority, epic=epic, title=title,
                description=description, acceptance_criteria=criteria, position=position,
            ))
        return _workspace(session)


# ---- Sprints ----

def create_sprint(payload) -> dict:
    with get_session() as session:
        session.add(Sprint(**payload.model_dump()))
        return _workspace(session)


def update_sprint(sprint_id: int, payload) -> dict:
    with get_session() as session:
        sprint = _get(session, Sprint, sprint_id, "Sprint")
        if sprint.status == "completed":
            raise ConflictError("A completed sprint can't be edited")
        if sprint.status == "active" and payload.start_date != sprint.start_date:
            raise ConflictError("The start date is fixed once a sprint is running")
        for field, value in payload.model_dump().items():
            setattr(sprint, field, value)
        return _workspace(session)


def delete_sprint(sprint_id: int) -> dict:
    with get_session() as session:
        sprint = _get(session, Sprint, sprint_id, "Sprint")
        if sprint.status != "planned":
            raise ConflictError("Only a sprint that hasn't started can be deleted")
        for item in _sprint_items(session, sprint_id):
            _place_in_sprint(session, item, None)
        session.flush()
        session.delete(sprint)
        return _workspace(session)


def start_sprint(actor_id: int, sprint_id: int) -> dict:
    with get_session() as session:
        sprint = _get(session, Sprint, sprint_id, "Sprint")
        if sprint.status != "planned":
            raise ConflictError("This sprint has already been started")
        running = session.query(Sprint).filter_by(status="active").first()
        if running:
            raise ConflictError(f"Complete {running.name} before starting another sprint")
        items = _sprint_items(session, sprint_id)
        if not items:
            raise AppError("Add at least one item to the sprint before starting it")
        unestimated = sum(1 for item in items if not item.points)
        if unestimated:
            raise AppError(f"Estimate every item first: {unestimated} still need story points")
        now = utcnow()
        today = _local_day(now)
        if sprint.end_date <= today:
            raise AppError("The end date has passed. Edit the sprint and choose a later one.")
        sprint.status = "active"
        sprint.started_at = now
        sprint.start_date = today
        sprint.committed_points = sum(item.points for item in items)
        for item in items:
            item.added_to_sprint_at = now
        session.add(AuditLog(actor_id=actor_id, entity_type="sprint", entity_id=sprint.id, action="start_sprint",
                             details={"committed_points": sprint.committed_points}))
        return _workspace(session)


def complete_sprint(actor_id: int, sprint_id: int, move_unfinished_to: int | None) -> dict:
    with get_session() as session:
        sprint = _get(session, Sprint, sprint_id, "Sprint")
        if sprint.status != "active":
            raise ConflictError("Only the running sprint can be completed")
        if move_unfinished_to is not None:
            target = _get(session, Sprint, move_unfinished_to, "Sprint")
            if target.status != "planned":
                raise ConflictError("Unfinished work can only move to a planned sprint")
        items = _sprint_items(session, sprint_id)
        now = utcnow()
        sprint.burndown = build_burndown(sprint, items, _local_day(now))
        sprint.completed_points = sum(i.points or 0 for i in items if i.status == "done")
        for item in items:
            if item.status != "done":
                _place_in_sprint(session, item, move_unfinished_to)
        sprint.status = "completed"
        sprint.completed_at = now
        session.add(AuditLog(actor_id=actor_id, entity_type="sprint", entity_id=sprint.id, action="complete_sprint",
                             details={"completed_points": sprint.completed_points}))
        return _workspace(session)


# ---- Daily scrum and retrospective ----

def save_standup(payload) -> dict:
    with get_session() as session:
        sprint = session.query(Sprint).filter_by(status="active").first()
        if not sprint:
            raise ConflictError("Start a sprint before posting a standup")
        _get(session, AgileMember, payload.member_id, "Team member")
        day = _local_day(utcnow())
        entry = session.query(Standup).filter_by(
            sprint_id=sprint.id, member_id=payload.member_id, day=day
        ).first()
        if not entry:
            entry = Standup(sprint_id=sprint.id, member_id=payload.member_id, day=day)
            session.add(entry)
        entry.yesterday = payload.yesterday
        entry.today = payload.today
        entry.blockers = payload.blockers
        return _workspace(session)


def add_retro_note(payload) -> dict:
    with get_session() as session:
        if _get(session, Sprint, payload.sprint_id, "Sprint").status == "planned":
            raise ConflictError("A retrospective needs a sprint that has started")
        session.add(RetroNote(**payload.model_dump()))
        return _workspace(session)


def vote_retro_note(note_id: int) -> dict:
    with get_session() as session:
        _get(session, RetroNote, note_id, "Retro note")
        session.query(RetroNote).filter_by(id=note_id).update({RetroNote.votes: RetroNote.votes + 1})
        session.expire_all()
        return _workspace(session)


def delete_retro_note(note_id: int) -> dict:
    with get_session() as session:
        session.delete(_get(session, RetroNote, note_id, "Retro note"))
        return _workspace(session)


def retro_note_to_backlog(note_id: int) -> dict:
    with get_session() as session:
        note = _get(session, RetroNote, note_id, "Retro note")
        if note.item_id:
            raise ConflictError("This action is already in the backlog")
        sprint = session.get(Sprint, note.sprint_id)
        item = WorkItem(
            title=note.text[:255], type="task", priority="should", epic="Process",
            description=f"From the {sprint.name} retrospective.\n\n{note.text}", position=_next_position(session),
        )
        session.add(item)
        session.flush()
        note.item_id = item.id
        return _workspace(session)
