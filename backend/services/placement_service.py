import mimetypes
from pathlib import Path
from typing import Optional

from graph.pipeline import check_candidate_eligibility
from middleware.error_handler import AppError, NotFoundError
from models import (
    Application,
    AuditLog,
    CandidateProfile,
    Document,
    JobPosting,
    utcnow,
)
from providers.db_provider import get_session, read_pii_vault
from services.candidate_service import create_application_for_candidate
from services.application_snapshot import (
    SNAPSHOT_VERSION,
    get_application_candidate_pii,
    get_application_resume_summary,
)


def _doc_summary_dict(doc: Document) -> dict:
    data = doc.to_dict(include_raw_text=True)
    data["has_file"] = bool(doc.blob_file and Path(doc.blob_file).is_file())
    return data


def list_students_directory(
    *,
    search: Optional[str] = None,
    passout_year: Optional[int] = None,
    semester: Optional[int] = None,
    department: Optional[str] = None,
    job_apply_banned: Optional[bool] = None,
) -> list[dict]:
    """List students with semester, ban, resume, and application bucket summaries."""
    with get_session() as session:
        query = session.query(CandidateProfile)
        if passout_year is not None:
            query = query.filter(CandidateProfile.passout_year == passout_year)
        if semester is not None:
            if semester == 0:
                query = query.filter(CandidateProfile.semester.is_(None))
            else:
                query = query.filter(CandidateProfile.semester == semester)
        if department:
            query = query.filter(CandidateProfile.department.ilike(f"%{department.strip()}%"))
        if job_apply_banned is not None:
            query = query.filter(CandidateProfile.job_apply_banned.is_(job_apply_banned))

        students = query.order_by(CandidateProfile.semester.asc(), CandidateProfile.id.asc()).all()
        search_lower = (search or "").strip().lower()
        results: list[dict] = []

        for s in students:
            pii = read_pii_vault(session, s.id)
            user_email = s.user.email if s.user else None
            if search_lower:
                haystack = " ".join(
                    filter(
                        None,
                        [
                            pii.get("name"),
                            user_email,
                            s.usn,
                            s.college,
                            s.department,
                            f"sem {s.semester}" if s.semester else None,
                            " ".join(s.skills or []),
                        ],
                    )
                ).lower()
                if search_lower not in haystack:
                    continue

            apps = s.applications
            docs = s.documents
            item = s.to_dict(include_pii=False)
            item["email"] = user_email
            item["user_id"] = s.user_id
            item["is_active"] = s.user.is_active if s.user else False
            item["is_banned"] = s.user.is_banned if s.user else False
            item["ban_reason"] = s.user.ban_reason if s.user else None
            item["pii"] = pii
            item["has_resume"] = len(docs) > 0
            item["document_count"] = len(docs)
            item["application_count"] = len(apps)
            item["eligible_count"] = sum(1 for a in apps if a.eligible)
            item["shortlisted_count"] = sum(
                1 for a in apps if a.status in {"shortlisted", "interview", "hired"}
            )
            item["hired_count"] = sum(1 for a in apps if a.status == "hired")
            item["in_progress_count"] = sum(
                1 for a in apps if a.status in {"applied", "shortlisted", "interview"}
            )
            item["rejected_count"] = sum(1 for a in apps if a.status == "rejected")
            item["applied_job_ids"] = [a.job_id for a in apps]
            results.append(item)

        return results


def get_student_full_details(student_id: int) -> dict:
    """Return student profile, PII, resumes, applied jobs, and status across all jobs."""
    with get_session() as session:
        student = session.get(CandidateProfile, student_id)
        if not student:
            raise NotFoundError("Student profile not found")

        apps = (
            session.query(Application)
            .filter_by(candidate_id=student.id)
            .order_by(Application.applied_on.desc())
            .all()
        )
        app_by_job_id = {app.job_id: app for app in apps}

        profile_data = student.to_dict(include_pii=False)
        profile_data["email"] = student.user.email if student.user else None
        profile_data["is_active"] = student.user.is_active if student.user else False
        profile_data["is_banned"] = student.user.is_banned if student.user else False
        profile_data["ban_reason"] = student.user.ban_reason if student.user else None
        profile_data["pii"] = read_pii_vault(session, student.id)
        profile_data["documents"] = [_doc_summary_dict(doc) for doc in student.documents]

        all_jobs = session.query(JobPosting).order_by(JobPosting.created_on.desc()).all()
        all_jobs_status: list[dict] = []
        for job in all_jobs:
            app = app_by_job_id.get(job.id)
            if app:
                all_jobs_status.append(
                    {
                        "job_id": job.id,
                        "role": job.role,
                        "company_id": job.company_id,
                        "company_name": job.company.company_name if job.company else None,
                        "job_status": job.status,
                        "min_cgpa": job.min_cgpa,
                        "allowed_grad_years": job.allowed_grad_years or [],
                        "min_exp_years": job.min_exp_years,
                        "application_id": app.id,
                        "application_status": app.status,
                        "status_bucket": app.status_bucket,
                        "eligible": app.eligible,
                        "ineligible_reason": app.ineligible_reason,
                        "applied_on": app.applied_on.isoformat() if app.applied_on else None,
                        "applied_by_role": app.applied_by_role or "candidate",
                        "score": app.score.to_dict() if app.score else None,
                    }
                )
            else:
                ok, reason, _ = check_candidate_eligibility(
                    candidate_cgpa=student.cgpa,
                    candidate_passout_year=student.passout_year,
                    candidate_exp_years=student.experience_years,
                    min_cgpa=job.min_cgpa,
                    allowed_grad_years=job.allowed_grad_years or [],
                    min_exp_years=job.min_exp_years,
                )
                all_jobs_status.append(
                    {
                        "job_id": job.id,
                        "role": job.role,
                        "company_id": job.company_id,
                        "company_name": job.company.company_name if job.company else None,
                        "job_status": job.status,
                        "min_cgpa": job.min_cgpa,
                        "allowed_grad_years": job.allowed_grad_years or [],
                        "min_exp_years": job.min_exp_years,
                        "application_id": None,
                        "application_status": "not_applied",
                        "status_bucket": "not_applied",
                        "eligible": ok,
                        "ineligible_reason": reason,
                        "applied_on": None,
                        "applied_by_role": None,
                        "score": None,
                    }
                )

        hired_count = sum(1 for a in apps if a.status_bucket == "hired")
        in_progress_count = sum(1 for a in apps if a.status_bucket == "in_progress")
        rejected_count = sum(1 for a in apps if a.status_bucket == "rejected")
        not_applied_count = sum(1 for row in all_jobs_status if row["status_bucket"] == "not_applied")

        return {
            "student": profile_data,
            "applications": [app.to_dict(include_job=True) for app in apps],
            "all_jobs_status": all_jobs_status,
            "summary": {
                "total_jobs": len(all_jobs),
                "applied_count": len(apps),
                "hired_count": hired_count,
                "in_progress_count": in_progress_count,
                "rejected_count": rejected_count,
                "not_applied_count": not_applied_count,
            },
        }


def get_student_resume_file(student_id: int, doc_id: Optional[int] = None) -> tuple[Path, str, str]:
    """Return (file_path, file_name, mimetype) for a student's uploaded resume document."""
    with get_session() as session:
        student = session.get(CandidateProfile, student_id)
        if not student:
            raise NotFoundError("Student profile not found")

        resume_doc = None
        if doc_id is not None:
            resume_doc = session.get(Document, doc_id)
            if not resume_doc or resume_doc.candidate_id != student.id:
                raise NotFoundError("Resume document not found for this student")
        elif student.default_resume_id:
            resume_doc = session.get(Document, student.default_resume_id)
        elif student.documents:
            resume_doc = sorted(student.documents, key=lambda d: d.id, reverse=True)[0]

        if not resume_doc or not resume_doc.blob_file:
            raise NotFoundError("No resume file uploaded for this student")

        file_path = Path(resume_doc.blob_file)
        if not file_path.is_file():
            raise NotFoundError("Resume file not found on storage")

        guessed_mime, _ = mimetypes.guess_type(resume_doc.file_name)
        mimetype = guessed_mime or "application/octet-stream"
        return file_path, resume_doc.file_name, mimetype


def set_student_job_ban(
    actor_id: int,
    actor_role: str,
    student_id: int,
    banned: bool,
    reason: Optional[str] = None,
) -> dict:
    """Ban or unban a student from applying (or being applied) for jobs."""
    with get_session() as session:
        student = session.get(CandidateProfile, student_id)
        if not student:
            raise NotFoundError("Student profile not found")

        student.job_apply_banned = bool(banned)
        if banned:
            student.job_ban_reason = (reason or "").strip() or "Restricted by placement faculty/admin"
            student.job_banned_by = actor_id
            student.job_banned_at = utcnow()
        else:
            student.job_ban_reason = None
            student.job_banned_by = None
            student.job_banned_at = None

        session.add(
            AuditLog(
                actor_id=actor_id,
                entity_type="candidate",
                entity_id=student.id,
                action="ban_student_from_jobs" if banned else "unban_student_from_jobs",
                details={"actor_role": actor_role, "banned": banned, "reason": student.job_ban_reason},
            )
        )
        data = student.to_dict(include_pii=False)
        data["pii"] = read_pii_vault(session, student.id)
        return data


def update_student_semester(
    actor_id: int,
    actor_role: str,
    student_id: int,
    *,
    semester: Optional[int] = None,
    department: Optional[str] = None,
) -> dict:
    """Update a student's semester and/or department from faculty or admin views."""
    with get_session() as session:
        student = session.get(CandidateProfile, student_id)
        if not student:
            raise NotFoundError("Student profile not found")

        if semester is not None:
            student.semester = int(semester)
        if department is not None:
            student.department = department.strip() or None

        session.add(
            AuditLog(
                actor_id=actor_id,
                entity_type="candidate",
                entity_id=student.id,
                action="update_student_semester",
                details={
                    "actor_role": actor_role,
                    "semester": student.semester,
                    "department": student.department,
                },
            )
        )
        data = student.to_dict(include_pii=False)
        data["pii"] = read_pii_vault(session, student.id)
        return data


def list_all_jobs(
    *,
    search: Optional[str] = None,
    status: Optional[str] = None,
    company_id: Optional[int] = None,
) -> list[dict]:
    """List all job postings across all companies for faculty and admin views."""
    with get_session() as session:
        query = session.query(JobPosting)
        if status:
            query = query.filter(JobPosting.status == status)
        if company_id:
            query = query.filter(JobPosting.company_id == company_id)

        jobs = query.order_by(JobPosting.created_on.desc()).all()
        search_lower = (search or "").strip().lower()
        results: list[dict] = []

        for job in jobs:
            if search_lower:
                haystack = " ".join(
                    filter(
                        None,
                        [
                            job.role,
                            job.requirement,
                            job.location,
                            " ".join(job.target_skills or []),
                            job.company.company_name if job.company else "",
                        ],
                    )
                ).lower()
                if search_lower not in haystack:
                    continue

            apps = job.applications
            item = job.to_dict(include_company=True)
            item["company_banned"] = bool(job.company and job.company.user and job.company.user.is_banned)
            item["total_applicants"] = len(apps)
            item["eligible_applicants"] = sum(1 for a in apps if a.eligible)
            item["hired_count"] = sum(1 for a in apps if a.status == "hired")
            item["in_progress_count"] = sum(
                1 for a in apps if a.status in {"applied", "shortlisted", "interview"}
            )
            item["rejected_count"] = sum(1 for a in apps if a.status == "rejected")
            results.append(item)

        return results


def get_job_overview_detail(job_id: int) -> dict:
    """Return full job posting details and all applicants with PII & resume metadata."""
    with get_session() as session:
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")

        job_data = job.to_dict(include_company=True)
        job_data["company_banned"] = bool(job.company and job.company.user and job.company.user.is_banned)
        job_data["total_applicants"] = len(job.applications)
        job_data["eligible_applicants"] = sum(1 for a in job.applications if a.eligible)

        applicants: list[dict] = []
        for app in job.applications:
            item = app.to_dict(include_candidate=True, include_job=False, include_pii=True)
            if app.candidate:
                item["candidate"]["pii"] = (
                    get_application_candidate_pii(app)
                    if (app.profile_snapshot or {}).get("version") == SNAPSHOT_VERSION
                    else read_pii_vault(session, app.candidate.id)
                )
            resume_summary = get_application_resume_summary(app)
            if resume_summary:
                item["resume_summary"] = resume_summary
            applicants.append(item)

        applicants.sort(
            key=lambda a: (
                -(1 if a.get("eligible") else 0),
                -float((a.get("score") or {}).get("hybrid_score") or 0.0),
                -float((a.get("score") or {}).get("cosine_raw") or 0.0),
                a["id"],
            )
        )

        return {
            "job": job_data,
            "applicants": applicants,
        }


def bulk_apply_students_to_job(
    actor_id: int,
    actor_role: str,
    job_id: int,
    *,
    student_ids: Optional[list[int]] = None,
    semester: Optional[int] = None,
    skip_ineligible: bool = False,
) -> dict:
    """
    Bulk-apply selected students (or all students in a semester) to a job using
    their existing profiles and resumes.
    """
    if (not student_ids) and semester is None:
        raise AppError("Select at least one student or specify a semester for bulk apply", status_code=400)

    with get_session() as session:
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        if job.company and job.company.user and job.company.user.is_banned:
            raise AppError("Cannot apply to a job from a banned company", status_code=400)
        if job.status != "open":
            raise AppError("This job posting is not open for applications", status_code=400)
        if job.valid_till and job.valid_till <= utcnow():
            raise AppError("Application deadline for this job has passed", status_code=400)

        query = session.query(CandidateProfile)
        if student_ids:
            query = query.filter(CandidateProfile.id.in_(student_ids))
        if semester is not None and semester > 0:
            query = query.filter(CandidateProfile.semester == semester)

        students = query.order_by(CandidateProfile.id.asc()).all()
        if not students:
            raise NotFoundError("No matching students found for the selected criteria")

        applied_count = 0
        eligible_applied_count = 0
        ineligible_applied_count = 0
        already_applied_count = 0
        skipped_banned_count = 0
        skipped_ineligible_count = 0
        results: list[dict] = []

        for student in students:
            pii = read_pii_vault(session, student.id)
            student_name = pii.get("name") or (student.user.email if student.user else f"Student #{student.id}")

            if student.user and (student.user.is_banned or not student.user.is_active):
                skipped_banned_count += 1
                results.append(
                    {
                        "student_id": student.id,
                        "name": student_name,
                        "usn": student.usn,
                        "semester": student.semester,
                        "outcome": "skipped_account_inactive_or_banned",
                        "reason": student.user.ban_reason or "Account inactive or banned",
                    }
                )
                continue

            if student.job_apply_banned:
                skipped_banned_count += 1
                results.append(
                    {
                        "student_id": student.id,
                        "name": student_name,
                        "usn": student.usn,
                        "semester": student.semester,
                        "outcome": "skipped_job_banned",
                        "reason": student.job_ban_reason or "Student is banned from applying for jobs",
                    }
                )
                continue

            existing = (
                session.query(Application)
                .filter_by(candidate_id=student.id, job_id=job.id)
                .first()
            )
            if existing:
                already_applied_count += 1
                results.append(
                    {
                        "student_id": student.id,
                        "name": student_name,
                        "usn": student.usn,
                        "semester": student.semester,
                        "outcome": "already_applied",
                        "application_id": existing.id,
                        "application_status": existing.status,
                    }
                )
                continue

            if skip_ineligible:
                ok, reason, _ = check_candidate_eligibility(
                    candidate_cgpa=student.cgpa,
                    candidate_passout_year=student.passout_year,
                    candidate_exp_years=student.experience_years,
                    min_cgpa=job.min_cgpa,
                    allowed_grad_years=job.allowed_grad_years or [],
                    min_exp_years=job.min_exp_years,
                )
                if not ok:
                    skipped_ineligible_count += 1
                    results.append(
                        {
                            "student_id": student.id,
                            "name": student_name,
                            "usn": student.usn,
                            "semester": student.semester,
                            "outcome": "skipped_ineligible",
                            "reason": reason,
                        }
                    )
                    continue

            app = create_application_for_candidate(
                session,
                student,
                job,
                actor_id=actor_id,
                actor_role=actor_role,
            )
            applied_count += 1
            if app.eligible:
                eligible_applied_count += 1
            else:
                ineligible_applied_count += 1

            results.append(
                {
                    "student_id": student.id,
                    "name": student_name,
                    "usn": student.usn,
                    "semester": student.semester,
                    "outcome": "applied",
                    "application_id": app.id,
                    "eligible": app.eligible,
                    "ineligible_reason": app.ineligible_reason,
                    "resume_id": app.resume_id,
                }
            )

        summary = {
            "job_id": job.id,
            "job_role": job.role,
            "company_name": job.company.company_name if job.company else None,
            "semester": semester,
            "total_targeted": len(students),
            "applied_count": applied_count,
            "eligible_applied_count": eligible_applied_count,
            "ineligible_applied_count": ineligible_applied_count,
            "already_applied_count": already_applied_count,
            "skipped_banned_count": skipped_banned_count,
            "skipped_ineligible_count": skipped_ineligible_count,
        }

        session.add(
            AuditLog(
                actor_id=actor_id,
                entity_type="job_posting",
                entity_id=job.id,
                action="bulk_apply_students",
                details={**summary, "actor_role": actor_role},
            )
        )

        return {**summary, "results": results}
