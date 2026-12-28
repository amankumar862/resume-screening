import mimetypes
from pathlib import Path
from typing import Optional

from middleware.error_handler import ForbiddenError, NotFoundError
from models import (
    Application,
    AuditLog,
    CompanyProfile,
    ContactPersonDetails,
    JobPosting,
)
from providers.db_provider import get_session, read_pii_vault
from providers.llm_provider import LLMProvider
from schemas.company_schema import (
    ApplicationStatusUpdateRequest,
    CompanyProfileUpdateRequest,
    JobCreateRequest,
    JobUpdateRequest,
)
from services.eligibility_service import reevaluate_job_applications
from services.application_snapshot import (
    SNAPSHOT_VERSION,
    get_application_candidate_pii,
    get_application_resume_summary,
)


def _get_company_for_user(session, user_id: int) -> CompanyProfile:
    company = session.query(CompanyProfile).filter_by(user_id=user_id).first()
    if not company:
        raise NotFoundError("Company profile not found")
    return company


def get_company_profile(user_id: int) -> dict:
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        return company.to_dict()


def update_company_profile(user_id: int, payload: CompanyProfileUpdateRequest) -> dict:
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        company.company_name = payload.company_name.strip()
        company.website_url = payload.website_url
        company.location = payload.location
        company.company_type = payload.company_type
        company.description = payload.description

        if payload.contact_person:
            cp_data = payload.contact_person
            if company.contact_person:
                company.contact_person.name = cp_data.name
                company.contact_person.email = cp_data.email
                company.contact_person.phone = cp_data.phone
                company.contact_person.designation = cp_data.designation
            else:
                cp = ContactPersonDetails(
                    name=cp_data.name,
                    email=cp_data.email,
                    phone=cp_data.phone,
                    designation=cp_data.designation,
                )
                session.add(cp)
                session.flush()
                company.contact_person_id = cp.id

        session.add(
            AuditLog(
                actor_id=user_id,
                entity_type="company",
                entity_id=company.id,
                action="update_company_profile",
            )
        )
        return company.to_dict()


def create_job_posting(user_id: int, payload: JobCreateRequest) -> dict:
    llm = LLMProvider()
    parsed_jd, parse_provider = llm.parse_job_description(payload.requirement, role_hint=payload.role)
    parsed_dict = parsed_jd.model_dump()
    parsed_dict["parse_provider"] = parse_provider

    target_skills = payload.target_skills or parsed_jd.target_skills or []

    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        job = JobPosting(
            company_id=company.id,
            role=payload.role.strip(),
            requirement=payload.requirement.strip(),
            target_skills=target_skills,
            parsed_jd=parsed_dict,
            min_cgpa=float(payload.min_cgpa),
            allowed_grad_years=[int(y) for y in payload.allowed_grad_years],
            min_exp_years=float(payload.min_exp_years),
            location=payload.location or company.location,
            ctc=payload.ctc,
            valid_till=payload.valid_till,
            status="open",
        )
        session.add(job)
        session.flush()

        session.add(
            AuditLog(
                actor_id=user_id,
                entity_type="job_posting",
                entity_id=job.id,
                action="create_job_posting",
                details={"role": job.role, "min_cgpa": job.min_cgpa},
            )
        )
        return job.to_dict(include_company=True)


def list_company_jobs(user_id: int) -> list[dict]:
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        jobs = (
            session.query(JobPosting)
            .filter_by(company_id=company.id)
            .order_by(JobPosting.created_on.desc())
            .all()
        )
        results: list[dict] = []
        for job in jobs:
            item = job.to_dict(include_company=True)
            apps = job.applications
            item["total_applicants"] = len(apps)
            item["eligible_applicants"] = sum(1 for a in apps if a.eligible)
            item["scored_applicants"] = sum(1 for a in apps if a.score and a.score.scored_at is not None)
            results.append(item)
        return results


def get_company_job_detail(user_id: int, job_id: int) -> dict:
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        if job.company_id != company.id:
            raise ForbiddenError("You do not own this job posting")

        data = job.to_dict(include_company=True)
        data["total_applicants"] = len(job.applications)
        data["eligible_applicants"] = sum(1 for a in job.applications if a.eligible)
        return data


def update_job_posting(user_id: int, job_id: int, payload: JobUpdateRequest) -> dict:
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        if job.company_id != company.id:
            raise ForbiddenError("You do not own this job posting")

        if payload.status == "banned" and job.status != "banned":
            raise ForbiddenError("Only an administrator can ban a job posting")
        if job.status == "banned" and payload.status not in (None, "banned"):
            raise ForbiddenError("An administrator-banned job can only be reopened by an administrator")

        cutoffs_changed = False
        if payload.role is not None:
            job.role = payload.role.strip()
        if payload.requirement is not None:
            job.requirement = payload.requirement.strip()
            llm = LLMProvider()
            parsed_jd, parse_provider = llm.parse_job_description(job.requirement, role_hint=job.role)
            parsed_dict = parsed_jd.model_dump()
            parsed_dict["parse_provider"] = parse_provider
            job.parsed_jd = parsed_dict
        if payload.target_skills is not None:
            job.target_skills = payload.target_skills
        if payload.min_cgpa is not None and float(payload.min_cgpa) != job.min_cgpa:
            job.min_cgpa = float(payload.min_cgpa)
            cutoffs_changed = True
        if payload.allowed_grad_years is not None and [int(y) for y in payload.allowed_grad_years] != (
            job.allowed_grad_years or []
        ):
            job.allowed_grad_years = [int(y) for y in payload.allowed_grad_years]
            cutoffs_changed = True
        if payload.min_exp_years is not None and float(payload.min_exp_years) != job.min_exp_years:
            job.min_exp_years = float(payload.min_exp_years)
            cutoffs_changed = True
        if payload.location is not None:
            job.location = payload.location
        if payload.ctc is not None:
            job.ctc = payload.ctc
        if payload.valid_till is not None:
            job.valid_till = payload.valid_till
        if payload.status is not None:
            job.status = payload.status

        reeval_summary = None
        if cutoffs_changed:
            reeval_summary = reevaluate_job_applications(session, job, actor_id=user_id)

        result = job.to_dict(include_company=True)
        if reeval_summary:
            result["reevaluation"] = reeval_summary
        return result


def get_job_applicants_for_company(
    user_id: int,
    job_id: int,
    *,
    eligible_only: Optional[bool] = None,
    status_filter: Optional[str] = None,
) -> list[dict]:
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        if job.company_id != company.id:
            raise ForbiddenError("You do not own this job posting")

        query = session.query(Application).filter_by(job_id=job.id)
        if eligible_only is True:
            query = query.filter(Application.eligible.is_(True))
        elif eligible_only is False:
            query = query.filter(Application.eligible.is_(False))
        if status_filter:
            query = query.filter(Application.status == status_filter)

        apps = query.all()
        enriched: list[dict] = []
        for app in apps:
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
            enriched.append(item)

        def _sort_key(a: dict):
            score = a.get("score") or {}
            is_elig = 1 if a.get("eligible") else 0
            hyb = float(score.get("hybrid_score") or 0.0)
            cos_raw = float(score.get("cosine_raw") or 0.0)
            return (-is_elig, -hyb, -cos_raw, a["id"])

        enriched.sort(key=_sort_key)
        return enriched


def update_application_status(
    user_id: int,
    application_id: int,
    payload: ApplicationStatusUpdateRequest,
) -> dict:
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        app = session.get(Application, application_id)
        if not app:
            raise NotFoundError("Application not found")
        if not app.job or app.job.company_id != company.id:
            raise ForbiddenError("You do not own the job for this application")

        prev_status = app.status
        app.status = payload.status
        session.add(
            AuditLog(
                actor_id=user_id,
                entity_type="application",
                entity_id=app.id,
                action="update_application_status",
                details={"from": prev_status, "to": payload.status},
            )
        )
        return app.to_dict(include_candidate=True, include_job=False)


def get_application_resume_file(user_id: int, application_id: int) -> tuple[Path, str, str]:
    """Return (file_path, file_name, mimetype) for an applicant's resume owned by this company."""
    with get_session() as session:
        company = _get_company_for_user(session, user_id)
        app = session.get(Application, application_id)
        if not app:
            raise NotFoundError("Application not found")
        if not app.job or app.job.company_id != company.id:
            raise ForbiddenError("You do not own the job for this application")

        resume_doc = app.resume
        if not resume_doc or not resume_doc.blob_file:
            raise NotFoundError("No resume file uploaded for this application")

        file_path = Path(resume_doc.blob_file)
        if not file_path.is_file():
            raise NotFoundError("Resume file not found on storage")

        guessed_mime, _ = mimetypes.guess_type(resume_doc.file_name)
        mimetype = guessed_mime or "application/octet-stream"
        return file_path, resume_doc.file_name, mimetype
