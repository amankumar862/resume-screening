from typing import Optional

from graph.pipeline import (
    build_jd_scoring_text,
    check_candidate_eligibility,
    intake_graph,
)
from graph.utils.text_utils import extract_text_from_bytes
from middleware.error_handler import AppError, ConflictError, ForbiddenError, NotFoundError
from models import (
    Application,
    ApplicationScore,
    AuditLog,
    CandidateProfile,
    Document,
    JobPosting,
    utcnow,
)
from providers.db_provider import get_session, read_pii_vault, upsert_pii_vault
from providers.storage_provider import StorageProvider
from retrievals.faiss_store import compute_candidate_cosine
from schemas.candidate_schema import CandidateProfileUpdateRequest
from services.application_snapshot import create_application_snapshot


def _get_candidate_for_user(session, user_id: int) -> CandidateProfile:
    candidate = session.query(CandidateProfile).filter_by(user_id=user_id).first()
    if not candidate:
        raise NotFoundError("Candidate profile not found")
    return candidate


def upload_and_parse_resume(user_id: int, filename: str, file_bytes: bytes) -> dict:
    if not file_bytes:
        raise AppError("Uploaded file is empty", status_code=400)

    raw_text = extract_text_from_bytes(filename, file_bytes)
    if not raw_text.strip():
        raise AppError("Could not extract readable text from resume", status_code=400)

    storage = StorageProvider()

    with get_session() as session:
        candidate = _get_candidate_for_user(session, user_id)
        stored_path = storage.save_resume(candidate.id, filename, file_bytes)

        result = intake_graph.invoke(
            {
                "candidate_id": candidate.id,
                "file_name": filename,
                "raw_text": raw_text,
            }
        )

        sanitized_text = result.get("sanitized_text", "")
        pii_contacts = result.get("pii_contacts") or {}
        parsed_data = result.get("parsed_data") or {}
        github_facts = result.get("github_facts") or {}

        doc = Document(
            candidate_id=candidate.id,
            file_name=filename,
            blob_file=stored_path,
            extracted_text=raw_text,
            sanitized_text=sanitized_text,
            parsed_data=parsed_data,
            github_data=github_facts,
        )
        session.add(doc)
        session.flush()

        # Store isolated PII & URLs strictly in PIIVault
        existing_pii = read_pii_vault(session, candidate.id)
        upsert_pii_vault(
            session,
            candidate.id,
            phone=(pii_contacts.get("phones") or [None])[0] or existing_pii.get("phone"),
            email=(pii_contacts.get("emails") or [None])[0] or existing_pii.get("email"),
            github_url=pii_contacts.get("github_url") or existing_pii.get("github_url"),
            linkedin_url=pii_contacts.get("linkedin_url") or existing_pii.get("linkedin_url"),
            other_urls=pii_contacts.get("other_urls") or existing_pii.get("other_urls") or [],
        )

        # Autofill structured academic & skill fields from sanitized parsed JSON
        if parsed_data.get("cgpa") is not None:
            candidate.cgpa = float(parsed_data["cgpa"])
        if parsed_data.get("college"):
            candidate.college = parsed_data["college"]
        if parsed_data.get("passout_year") is not None:
            candidate.passout_year = int(parsed_data["passout_year"])
        if parsed_data.get("experience_years") is not None:
            candidate.experience_years = float(parsed_data["experience_years"])
        if parsed_data.get("skills"):
            candidate.skills = parsed_data["skills"]
        if parsed_data.get("programming_languages"):
            candidate.programming_languages = parsed_data["programming_languages"]
        if parsed_data.get("achievements"):
            candidate.achievements = parsed_data["achievements"]
        if parsed_data.get("resume_formatted_text"):
            candidate.resume_summary = parsed_data["resume_formatted_text"]

        candidate.default_resume_id = doc.id

        session.add(
            AuditLog(
                actor_id=user_id,
                entity_type="document",
                entity_id=doc.id,
                action="resume_upload_and_parse",
                details={
                    "parse_provider": result.get("parse_provider"),
                    "github_selection_mode": github_facts.get("selection_mode"),
                    "github_verified_repos": github_facts.get("verified_repo_count", 0),
                },
            )
        )

        return {
            "document": doc.to_dict(include_raw_text=False),
            "profile": candidate.to_dict(include_pii=False),
            "pii": read_pii_vault(session, candidate.id),
            "parse_provider": result.get("parse_provider"),
            "github_facts": github_facts,
        }


def get_candidate_profile(user_id: int) -> dict:
    with get_session() as session:
        candidate = _get_candidate_for_user(session, user_id)
        data = candidate.to_dict(include_pii=False)
        data["pii"] = read_pii_vault(session, candidate.id)
        data["documents"] = [doc.to_dict(include_raw_text=False) for doc in candidate.documents]
        return data


def update_candidate_profile(user_id: int, payload: CandidateProfileUpdateRequest) -> dict:
    with get_session() as session:
        candidate = _get_candidate_for_user(session, user_id)

        if payload.usn is not None:
            candidate.usn = payload.usn.strip() or None
        if payload.college is not None:
            candidate.college = payload.college.strip() or None
        if payload.department is not None:
            candidate.department = payload.department.strip() or None
        if payload.semester is not None:
            candidate.semester = int(payload.semester)
        if payload.cgpa is not None:
            candidate.cgpa = float(payload.cgpa)
        if payload.passout_year is not None:
            candidate.passout_year = int(payload.passout_year)
        if payload.experience_years is not None:
            candidate.experience_years = float(payload.experience_years)
        if payload.skills is not None:
            candidate.skills = payload.skills
        if payload.programming_languages is not None:
            candidate.programming_languages = payload.programming_languages
        if payload.achievements is not None:
            candidate.achievements = payload.achievements
        if payload.resume_summary is not None:
            candidate.resume_summary = payload.resume_summary
        if payload.default_resume_id is not None:
            doc = session.get(Document, payload.default_resume_id)
            if not doc or doc.candidate_id != candidate.id:
                raise NotFoundError("Selected resume document not found")
            candidate.default_resume_id = doc.id

        upsert_pii_vault(
            session,
            candidate.id,
            name=payload.name,
            phone=payload.phone,
            email=payload.email,
            github_url=payload.github_url,
            linkedin_url=payload.linkedin_url,
        )

        data = candidate.to_dict(include_pii=False)
        data["pii"] = read_pii_vault(session, candidate.id)
        return data


def list_jobs_for_candidate(
    user_id: int,
    *,
    search: Optional[str] = None,
    company_id: Optional[int] = None,
) -> list[dict]:
    with get_session() as session:
        candidate = _get_candidate_for_user(session, user_id)
        applied_map = {app.job_id: app for app in candidate.applications}

        query = session.query(JobPosting).filter(
            JobPosting.status == "open",
            (JobPosting.valid_till.is_(None)) | (JobPosting.valid_till > utcnow()),
        )
        if company_id:
            query = query.filter(JobPosting.company_id == company_id)

        jobs = query.order_by(JobPosting.created_on.desc()).all()
        results: list[dict] = []
        search_lower = (search or "").strip().lower()

        for job in jobs:
            if job.company and job.company.user and job.company.user.is_banned:
                continue
            if search_lower:
                haystack = " ".join(
                    [
                        job.role or "",
                        job.requirement or "",
                        " ".join(job.target_skills or []),
                        job.company.company_name if job.company else "",
                    ]
                ).lower()
                if search_lower not in haystack:
                    continue

            ok, reason, _ = check_candidate_eligibility(
                candidate_cgpa=candidate.cgpa,
                candidate_passout_year=candidate.passout_year,
                candidate_exp_years=candidate.experience_years,
                min_cgpa=job.min_cgpa,
                allowed_grad_years=job.allowed_grad_years or [],
                min_exp_years=job.min_exp_years,
            )
            existing_app = applied_map.get(job.id)
            item = job.to_dict(include_company=True)
            item["already_applied"] = existing_app is not None
            item["application_status"] = existing_app.status if existing_app else None
            item["application_status_bucket"] = existing_app.status_bucket if existing_app else "not_applied"
            item["applied_by_role"] = existing_app.applied_by_role if existing_app else None
            item["candidate_eligible_preview"] = ok
            item["candidate_ineligible_reason"] = reason
            item["job_apply_banned"] = candidate.job_apply_banned
            item["job_ban_reason"] = candidate.job_ban_reason
            results.append(item)

        return results


def create_application_for_candidate(
    session,
    candidate: CandidateProfile,
    job: JobPosting,
    *,
    resume_id: Optional[int] = None,
    actor_id: Optional[int] = None,
    actor_role: str = "candidate",
) -> Application:
    """
    Shared deterministic application creation path for single candidate apply
    and faculty/admin bulk apply.
    """
    selected_resume_id = resume_id or candidate.default_resume_id
    doc = None
    if selected_resume_id:
        doc = session.get(Document, selected_resume_id)
        if not doc or doc.candidate_id != candidate.id:
            if resume_id is not None:
                raise NotFoundError("Resume document not found")
            doc = None

    if doc is None and candidate.documents:
        # Fallback to most recently uploaded document if default_resume_id was unset
        doc = sorted(candidate.documents, key=lambda d: d.id, reverse=True)[0]

    snapshot = create_application_snapshot(session, candidate, doc)
    candidate_snapshot = snapshot["candidate"]
    resume_snapshot = snapshot["resume"] or {}

    eligible, reason, audit = check_candidate_eligibility(
        candidate_cgpa=candidate_snapshot["cgpa"],
        candidate_passout_year=candidate_snapshot["passout_year"],
        candidate_exp_years=candidate_snapshot["experience_years"],
        min_cgpa=job.min_cgpa,
        allowed_grad_years=job.allowed_grad_years or [],
        min_exp_years=job.min_exp_years,
    )

    # Embed before the first write. Loading the model can take many seconds, and SQLite
    # blocks every other writer from the first flush until this transaction commits.
    cosine_raw = 0.0
    if eligible:
        jd_text = build_jd_scoring_text(
            role=job.role,
            requirement=job.requirement,
            target_skills=job.target_skills,
        )
        cosine_raw = compute_candidate_cosine(jd_text, snapshot["scoring_text"])

    application = Application(
        candidate_id=candidate.id,
        job_id=job.id,
        resume_id=doc.id if doc else None,
        eligible=eligible,
        ineligible_reason=reason,
        status="applied",
        profile_snapshot=snapshot,
        applied_by_user_id=actor_id,
        applied_by_role=actor_role,
    )
    session.add(application)
    session.flush()

    if eligible:
        app_score = ApplicationScore(
            application_id=application.id,
            bm25_raw=0.0,
            cosine_raw=cosine_raw,
            bm25_score=0.0,
            cosine_score=0.0,
            hybrid_score=0.0,
            matched_skills=[],
            github_evidence=resume_snapshot.get("github_data") or {},
            eligibility_audit=audit,
            scored_at=None,
        )
        session.add(app_score)

    session.add(
        AuditLog(
            actor_id=actor_id,
            entity_type="application",
            entity_id=application.id,
            action="bulk_apply_job" if actor_role in {"faculty", "admin"} else "apply_job",
            details={
                "job_id": job.id,
                "candidate_id": candidate.id,
                "applied_by_role": actor_role,
                "eligible": eligible,
                "ineligible_reason": reason,
            },
        )
    )
    return application


def apply_to_job(user_id: int, job_id: int, resume_id: Optional[int] = None) -> dict:
    with get_session() as session:
        candidate = _get_candidate_for_user(session, user_id)
        if candidate.job_apply_banned:
            reason = f": {candidate.job_ban_reason}" if candidate.job_ban_reason else ""
            raise ForbiddenError(f"You are currently banned from applying to jobs{reason}")

        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        if job.company and job.company.user and job.company.user.is_banned:
            raise AppError("This company is currently suspended", status_code=400)
        if job.status != "open":
            raise AppError("This job posting is no longer accepting applications", status_code=400)
        if job.valid_till and job.valid_till <= utcnow():
            raise AppError("Application deadline for this job has passed", status_code=400)

        existing = session.query(Application).filter_by(candidate_id=candidate.id, job_id=job.id).first()
        if existing:
            raise ConflictError("You have already applied to this job")

        application = create_application_for_candidate(
            session,
            candidate,
            job,
            resume_id=resume_id,
            actor_id=user_id,
            actor_role="candidate",
        )
        return application.to_dict(include_job=True)


def get_candidate_applications(user_id: int) -> list[dict]:
    with get_session() as session:
        candidate = _get_candidate_for_user(session, user_id)
        apps = (
            session.query(Application)
            .filter_by(candidate_id=candidate.id)
            .order_by(Application.applied_on.desc())
            .all()
        )
        return [app.to_dict(include_job=True) for app in apps]
