"""Sample data. Every person, company and sprint here is invented.

Resumes, applications and rankings go through the real services, so the scores are real
output for invented people. Sprint history is written directly because it has to be backdated.
"""

import shutil
from contextlib import suppress
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import fitz

from config import Config

DEMO_PASSWORD = "demo-only-password"
DEMO_ACCOUNTS = [
    {"label": "Student", "email": "aarav@demo.example"},
    {"label": "Company", "email": "talent@northwind.example"},
    {"label": "Faculty", "email": "faculty@demo.example"},
    {"label": "Placement admin", "email": "admin@demo.example"},
]

COMPANIES = [
    ("talent@northwind.example", "Northwind Labs", "Bengaluru", "startup", True, "Priya Menon"),
    ("jobs@bluekite.example", "Bluekite Systems", "Hyderabad", "enterprise", True, "Arjun Bhat"),
    ("hr@saffronai.example", "Saffron AI", "Pune", "startup", False, "Neha Kulkarni"),
]

# company, role, CTC, minimum CGPA, skills, description
JOBS = [
    (0, "Backend Developer", "12 LPA", 7.5, ["Python", "Flask", "PostgreSQL", "Docker", "REST"],
     "Build and run the Python services behind our logistics platform. You will design REST APIs, tune PostgreSQL queries and ship with Docker."),
    (0, "Frontend Developer", "11 LPA", 7.0, ["React", "JavaScript", "CSS", "TypeScript"],
     "Build fast, accessible React interfaces with our design team. You will own features from first sketch to production."),
    (1, "Data Analyst", "9 LPA", 7.0, ["SQL", "Python", "Power BI", "Excel"],
     "Turn operations data into decisions. You will write SQL, build Power BI dashboards and explain what the numbers mean."),
    (1, "Cloud Engineer", "13 LPA", 8.0, ["AWS", "Docker", "Kubernetes", "Linux"],
     "Keep our cloud reliable. You will automate deployments on AWS, run Kubernetes and improve monitoring."),
    (2, "Machine Learning Intern", "6 LPA", 8.0, ["Python", "PyTorch", "NLP", "SQL"],
     "Train and evaluate language models for Indian languages with a small research team."),
]

BACKEND = (["Flask", "PostgreSQL", "Docker", "REST"], ["Python", "SQL"], "a hostel booking API with Flask and PostgreSQL, deployed with Docker")
FRONTEND = (["React", "CSS", "TypeScript"], ["JavaScript", "TypeScript"], "a React timetable planner used by two departments")
DATA = (["Power BI", "Excel", "SQL"], ["Python", "SQL"], "a Power BI dashboard that tracks library usage from SQL data")
CLOUD = (["AWS", "Docker", "Kubernetes", "Linux"], ["Python", "Bash"], "a Kubernetes cluster on AWS that hosts club websites")
ML = (["PyTorch", "NLP", "Pandas"], ["Python"], "a PyTorch model that classifies Kannada news with NLP")

# name, CGPA, semester, track
STUDENTS = [
    ("Aarav Sharma", 8.7, 7, BACKEND), ("Diya Nair", 9.1, 7, ML), ("Kabir Rao", 7.9, 7, BACKEND),
    ("Meera Iyer", 8.2, 7, FRONTEND), ("Rohan Das", 6.9, 7, BACKEND), ("Sana Khan", 8.8, 7, CLOUD),
    ("Vikram Shetty", 7.6, 7, DATA), ("Zoya Pinto", 9.0, 7, FRONTEND), ("Ishaan Gupta", 7.2, 7, FRONTEND),
    ("Tara Joshi", 8.4, 7, DATA), ("Nikhil Reddy", 8.1, 7, CLOUD), ("Ananya Bose", 9.3, 7, ML),
    ("Farhan Ali", 7.8, 7, BACKEND), ("Lakshmi Hegde", 8.6, 5, DATA), ("Dev Patel", 7.4, 5, BACKEND),
    ("Riya Thomas", 8.0, 5, FRONTEND), ("Manav Kapoor", 6.7, 5, CLOUD), ("Pooja Verma", 8.9, 5, ML),
]

TEAM = [("Asha Kulkarni", "product_owner"), ("Ravi Prakash", "scrum_master"), ("Nisha Fernandes", "developer"), ("Kiran Gowda", "developer")]

# title, type, priority, epic, points, member index, day finished (None = not finished)
SPRINT_ONE = [
    ("As a student, I can upload my resume and see it parsed", "story", "must", "Student portal", 5, 2, 4),
    ("Hide phone, email and links before scoring", "task", "must", "Privacy", 5, 3, 7),
    ("As a company, I can post a job with cutoffs", "story", "must", "Company portal", 3, 2, 9),
    ("Role-based sign in", "task", "must", "Security", 3, 3, 3),
    ("Import students from a spreadsheet", "story", "should", "Administration", 5, 2, None),
]
SPRINT_TWO = [
    ("Rank applicants by keyword and meaning", "story", "must", "Scoring", 8, 3, 6),
    ("Show why a student missed a cutoff", "story", "must", "Scoring", 3, 2, 4),
    ("Faculty can apply a whole semester at once", "story", "should", "Faculty portal", 5, 2, 10),
    ("Ranking changes when two scores tie", "bug", "must", "Scoring", 2, 3, 8),
    ("Compare embedding models for accuracy", "spike", "could", "Scoring", 3, 3, 12),
]
# title, type, priority, epic, points, member index, status, day finished
SPRINT_THREE = [
    ("Drag candidates through hiring stages", "story", "must", "Company portal", 5, 2, "done", 2),
    ("Sprint board with drag and drop", "story", "must", "Agile", 5, 3, "done", 4),
    ("Burndown and velocity charts", "story", "should", "Agile", 3, 2, "review", None),
    ("Dark and light glass theme", "task", "should", "Design", 3, 3, "review", None),
    ("Import students from a spreadsheet", "story", "should", "Administration", 5, 2, "in_progress", None),
    ("Resume preview fails for scanned PDFs", "bug", "must", "Student portal", 3, 3, "in_progress", None),
    ("Email students when their status changes", "story", "should", "Student portal", 3, 2, "todo", None),
]


def _resume_pdf(name, email, usn, cgpa, track) -> bytes:
    skills, languages, project = track
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    lines = [
        (name, 22), (f"{email} | +91 90000 00000", 10), ("", 8),
        ("Education", 14), ("Demo Institute of Technology, B.E. Computer Science", 11),
        (f"USN {usn} | CGPA: {cgpa}/10 | 2023 - 2027", 11), ("", 8),
        ("Skills", 14), (", ".join(languages + skills), 11), ("", 8),
        ("Project", 14), (f"Built {project}.", 11), ("Wrote tests, documentation and a short demo for the team.", 11), ("", 8),
        ("Achievements", 14), ("Finalist, college hackathon", 11),
    ]
    for text, size in lines:
        page.insert_text((64, y), text, fontsize=size, fontname="hebo" if size >= 14 else "helv")
        y += size + 9
    return doc.tobytes()


def _seed_sprints(session, today):
    from models import AgileMember, RetroNote, Sprint, Standup, WorkItem
    from services.agile_service import PROJECT_BACKLOG, build_burndown

    def noon(day):
        return datetime.combine(day, time(12)).astimezone().astimezone(timezone.utc).replace(tzinfo=None)

    members = [AgileMember(name=name, role=role) for name, role in TEAM]
    session.add_all(members)
    session.flush()
    position = 0

    def add_sprint(name, goal, start, length, rows, active=False):
        nonlocal position
        committed = sum(row[4] for row in rows)
        sprint = Sprint(
            name=name, goal=goal, start_date=start, end_date=start + timedelta(days=length),
            status="active" if active else "completed", committed_points=committed, started_at=noon(start),
        )
        session.add(sprint)
        session.flush()
        items = []
        for title, kind, priority, epic, points, member, *progress in rows:
            status, finished = progress if active else ("done" if progress[0] is not None else "todo", progress[0])
            position += 1
            items.append(WorkItem(
                title=title, type=kind, priority=priority, epic=epic, points=points, status=status, position=position,
                sprint_id=sprint.id, assignee_id=members[member].id, added_to_sprint_at=noon(start),
                completed_at=noon(start + timedelta(days=finished)) if finished is not None else None,
            ))
        session.add_all(items)
        if not active:
            sprint.burndown = build_burndown(sprint, items, sprint.end_date)
            sprint.completed_points = sum(item.points for item in items if item.status == "done")
            sprint.completed_at = noon(sprint.end_date)
            for item in items:
                if item.status != "done":  # carried into the next sprint plan
                    session.expunge(item)
        session.flush()
        return sprint

    add_sprint("Sprint 1", "Students and companies can sign up and get started", today - timedelta(days=34), 13, SPRINT_ONE)
    second = add_sprint("Sprint 2", "Every ranking can be explained", today - timedelta(days=20), 13, SPRINT_TWO)
    third = add_sprint("Sprint 3", "Recruiters and the team can both work from a board", today - timedelta(days=6), 13, SPRINT_THREE, True)

    for kind, priority, epic, title, description, criteria in PROJECT_BACKLOG[1:8]:
        position += 1
        session.add(WorkItem(
            type=kind, priority=priority, epic=epic, title=title, description=description, acceptance_criteria=criteria,
            position=position, points={"Security": 3, "Quality": 8, "Administration": 2}.get(epic),
        ))

    yesterday = today - timedelta(days=1)
    for day, member, before, now, blocker in [
        (yesterday, 2, "Finished the hiring board", "Start the velocity chart", None),
        (yesterday, 3, "Drag and drop on the sprint board", "Polish the dark theme", None),
        (today, 2, "Velocity chart is in review", "Spreadsheet import", None),
        (today, 3, "Dark theme is in review", "Fix scanned resume preview", "Need a sample scanned PDF"),
    ]:
        session.add(Standup(sprint_id=third.id, member_id=members[member].id, day=day, yesterday=before, today=now, blockers=blocker))
    for sprint, category, text, votes in [
        (second, "well", "Scoring rules were agreed before coding", 3),
        (third, "well", "Reviews finished within a day", 4),
        (third, "well", "Both boards share one component", 2),
        (third, "improve", "Two items were too big to finish in a week", 3),
        (third, "action", "Split anything above 5 points before planning", 4),
    ]:
        session.add(RetroNote(sprint_id=sprint.id, category=category, text=text, votes=votes))


def sample_emails() -> list[str]:
    return [company[0] for company in COMPANIES] + [f"{student[0].split()[0].lower()}@demo.example" for student in STUDENTS]


def _add_user(session, email: str, role: str, password_hash: str) -> int:
    from models import User

    user = User(email=email, password_hash=password_hash, role=role, is_active=True)
    session.add(user)
    session.flush()
    return user.id


def seed_people(actor_id: int | None) -> None:
    """Add the sample companies, jobs, students and applications to whichever database is configured."""
    from models import Application, CandidateProfile, CompanyProfile, ContactPersonDetails, JobPosting, utcnow
    from providers.db_provider import get_session, upsert_pii_vault
    from services.auth_service import hash_password
    from services.batch_scoring_service import run_batch_scoring_for_job
    from services.candidate_service import upload_and_parse_resume
    from services.placement_service import bulk_apply_students_to_job

    password = hash_password(DEMO_PASSWORD)

    with get_session() as session:
        companies = []
        for email, name, location, kind, verified, contact in COMPANIES:
            person = ContactPersonDetails(name=contact, email=email, designation="Recruiter")
            session.add(person)
            session.flush()
            company = CompanyProfile(user_id=_add_user(session, email, "company", password), company_name=name, location=location,
                                     company_type=kind, verified=verified, contact_person_id=person.id)
            session.add(company)
            companies.append(company)
        session.flush()
        jobs = [
            JobPosting(company_id=companies[c].id, role=role, ctc=ctc, min_cgpa=cgpa, target_skills=skills, requirement=text,
                       allowed_grad_years=[2027], location=COMPANIES[c][2], valid_till=utcnow() + timedelta(days=6 + index * 3))
            for index, (c, role, ctc, cgpa, skills, text) in enumerate(JOBS)
        ]
        session.add_all(jobs)
        session.flush()
        job_ids = [job.id for job in jobs]

    student_ids = []
    for index, (name, cgpa, semester, track) in enumerate(STUDENTS, 1):
        email = f"{name.split()[0].lower()}@demo.example"
        usn = f"1DM23CS{index:03d}"
        with get_session() as session:
            user_id = _add_user(session, email, "candidate", password)
            profile = CandidateProfile(user_id=user_id, usn=usn)
            session.add(profile)
            session.flush()
            student_ids.append(profile.id)
        upload_and_parse_resume(user_id, f"{name.replace(' ', '_')}_resume.pdf", _resume_pdf(name, email, usn, cgpa, track))
        with get_session() as session:
            profile = session.get(CandidateProfile, student_ids[-1])
            profile.college, profile.department = "Demo Institute of Technology", "CSE"
            profile.semester, profile.cgpa, profile.passout_year = semester, cgpa, 2027
            profile.skills, profile.programming_languages = list(track[0]), list(track[1])
            profile.achievements = ["Finalist, college hackathon"]
            profile.resume_summary = f"Computer science student who built {track[2]}."
            upsert_pii_vault(session, profile.id, name=name, email=email, phone="+91 90000 00000")
        print(f"  {index}/{len(STUDENTS)} {name}")

    # Aarav (the demo student) has not applied for the Cloud Engineer job, so the demo can show applying.
    everyone, final_year = student_ids, student_ids[:13]
    for job_index, applicants in [(0, final_year), (1, final_year[:10]), (2, everyone), (3, final_year[1:]), (4, final_year[1:8])]:
        bulk_apply_students_to_job(actor_id, "admin", job_ids[job_index], student_ids=applicants)
    # The Backend Developer job stays unscored so the demo can run the scoring live.
    for job_index in (1, 2):
        run_batch_scoring_for_job(job_ids[job_index], actor_id=actor_id, mark_scored=True)

    with get_session() as session:
        for job_index, stages in ((1, ["hired", "interview", "interview", "shortlisted", "rejected"]), (2, ["interview", "shortlisted", "shortlisted"])):
            ranked = [a for a in session.query(Application).filter_by(job_id=job_ids[job_index], eligible=True) if a.score]
            ranked.sort(key=lambda a: a.score.hybrid_score, reverse=True)
            for application, stage in zip(ranked, stages):
                application.status = stage


def remove_people() -> int:
    """Delete the sample accounts with everything that belongs to them, including their resume files."""
    from models import ContactPersonDetails, User
    from providers.db_provider import get_session

    with get_session() as session:
        users = session.query(User).filter(User.email.in_(sample_emails())).all()
        files = [doc.blob_file for user in users if user.candidate_profile for doc in user.candidate_profile.documents]
        for user in users:
            session.delete(user)
        session.flush()
        session.query(ContactPersonDetails).filter(
            ContactPersonDetails.email.in_([company[0] for company in COMPANIES])
        ).delete(synchronize_session=False)
        removed = len(users)
    for path in files:
        with suppress(OSError):
            Path(path).unlink()
    return removed


def seed_demo() -> None:
    if not Config.DEMO_MODE:
        raise SystemExit("Refusing to rebuild the database outside demo mode")
    shutil.rmtree(Config.DEMO_DIR, ignore_errors=True)
    Config.DEMO_DIR.mkdir(parents=True, exist_ok=True)

    from models import FacultyProfile
    from providers.db_provider import get_session, init_db
    from services.auth_service import hash_password

    init_db()
    password = hash_password(DEMO_PASSWORD)
    with get_session() as session:
        admin_id = _add_user(session, "admin@demo.example", "admin", password)
        faculty_id = _add_user(session, "faculty@demo.example", "faculty", password)
        session.add(FacultyProfile(user_id=faculty_id, name="Prof. Kavya Rao", department="CSE", college="Demo Institute of Technology", designation="Placement coordinator"))
    seed_people(admin_id)
    with get_session() as session:
        _seed_sprints(session, datetime.now().date())
