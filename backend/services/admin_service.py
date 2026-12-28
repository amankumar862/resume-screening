from typing import Optional

from middleware.error_handler import AppError, NotFoundError
from models import (
    Application,
    AuditLog,
    BulkImportJob,
    CompanyProfile,
    ContactPersonDetails,
    FacultyProfile,
    JobPosting,
    User,
)
from providers.db_provider import get_session
from services.placement_service import (
    get_student_full_details,
    list_students_directory,
)


def list_students(
    *,
    search: Optional[str] = None,
    passout_year: Optional[int] = None,
    semester: Optional[int] = None,
    department: Optional[str] = None,
    job_apply_banned: Optional[bool] = None,
) -> list[dict]:
    return list_students_directory(
        search=search,
        passout_year=passout_year,
        semester=semester,
        department=department,
        job_apply_banned=job_apply_banned,
    )


def get_student_profile_and_applications(student_id: int) -> dict:
    return get_student_full_details(student_id)


def list_faculty(*, search: Optional[str] = None) -> list[dict]:
    with get_session() as session:
        faculty_rows = session.query(FacultyProfile).order_by(FacultyProfile.id.asc()).all()
        search_lower = (search or "").strip().lower()
        results: list[dict] = []
        for fac in faculty_rows:
            user_email = fac.user.email if fac.user else None
            if search_lower:
                haystack = " ".join(
                    filter(
                        None,
                        [
                            fac.name,
                            user_email,
                            fac.employee_id,
                            fac.college,
                            fac.department,
                            fac.designation,
                        ],
                    )
                ).lower()
                if search_lower not in haystack:
                    continue
            item = fac.to_dict()
            item["email"] = user_email
            item["is_active"] = fac.user.is_active if fac.user else False
            item["is_banned"] = fac.user.is_banned if fac.user else False
            item["ban_reason"] = fac.user.ban_reason if fac.user else None
            results.append(item)
        return results


def list_companies(*, search: Optional[str] = None) -> list[dict]:
    with get_session() as session:
        companies = session.query(CompanyProfile).order_by(CompanyProfile.id.asc()).all()
        search_lower = (search or "").strip().lower()
        results: list[dict] = []
        for comp in companies:
            user_email = comp.user.email if comp.user else None
            if search_lower:
                haystack = " ".join(
                    filter(None, [comp.company_name, comp.location, comp.company_type, user_email])
                ).lower()
                if search_lower not in haystack:
                    continue
            item = comp.to_dict()
            item["email"] = user_email
            item["is_active"] = comp.user.is_active if comp.user else False
            item["is_banned"] = comp.user.is_banned if comp.user else False
            item["ban_reason"] = comp.user.ban_reason if comp.user else None
            item["job_count"] = len(comp.jobs)
            item["open_job_count"] = sum(1 for j in comp.jobs if j.status == "open")
            results.append(item)
        return results


def get_company_jobs_admin(company_id: int) -> dict:
    with get_session() as session:
        company = session.get(CompanyProfile, company_id)
        if not company:
            raise NotFoundError("Company not found")

        jobs = (
            session.query(JobPosting)
            .filter_by(company_id=company.id)
            .order_by(JobPosting.created_on.desc())
            .all()
        )
        job_list: list[dict] = []
        for j in jobs:
            item = j.to_dict(include_company=True)
            item["total_applicants"] = len(j.applications)
            item["eligible_applicants"] = sum(1 for a in j.applications if a.eligible)
            job_list.append(item)

        company_dict = company.to_dict()
        company_dict["is_banned"] = company.user.is_banned if company.user else False
        return {
            "company": company_dict,
            "jobs": job_list,
        }


def set_company_verified(admin_id: int, company_id: int, verified: bool) -> dict:
    with get_session() as session:
        company = session.get(CompanyProfile, company_id)
        if not company:
            raise NotFoundError("Company not found")
        company.verified = verified
        session.add(
            AuditLog(
                actor_id=admin_id,
                entity_type="company",
                entity_id=company.id,
                action="verify_company",
                details={"verified": verified},
            )
        )
        return company.to_dict()


def set_user_banned(admin_id: int, user_id: int, banned: bool, reason: Optional[str] = None) -> dict:
    with get_session() as session:
        user = session.get(User, user_id)
        if not user:
            raise NotFoundError("User account not found")
        if user.id == admin_id or user.role == "admin":
            raise AppError("Admin accounts cannot be banned via this action", status_code=400)

        user.is_banned = bool(banned)
        user.ban_reason = ((reason or "").strip() or "Suspended by administrator") if banned else None

        session.add(
            AuditLog(
                actor_id=admin_id,
                entity_type="user",
                entity_id=user.id,
                action="ban_user" if banned else "unban_user",
                details={"role": user.role, "email": user.email, "banned": banned, "reason": user.ban_reason},
            )
        )
        return user.to_dict()


def delete_user_account(admin_id: int, user_id: int) -> dict:
    with get_session() as session:
        user = session.get(User, user_id)
        if not user:
            raise NotFoundError("User account not found")
        if user.id == admin_id or user.role == "admin":
            raise AppError("Admin accounts cannot be deleted via this action", status_code=400)

        deleted_info = {"user_id": user.id, "email": user.email, "role": user.role}

        # Clean up orphaned contact_person_details if deleting a company
        contact_person_id = None
        if user.role == "company" and user.company_profile:
            contact_person_id = user.company_profile.contact_person_id

        session.delete(user)
        session.flush()

        if contact_person_id:
            cp = session.get(ContactPersonDetails, contact_person_id)
            if cp:
                session.delete(cp)

        session.add(
            AuditLog(
                actor_id=admin_id,
                entity_type="user",
                entity_id=deleted_info["user_id"],
                action="delete_user_account",
                details=deleted_info,
            )
        )
        return {"deleted": True, **deleted_info}


def set_job_status_admin(admin_id: int, job_id: int, status: str, reason: Optional[str] = None) -> dict:
    with get_session() as session:
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        prev_status = job.status
        job.status = status

        session.add(
            AuditLog(
                actor_id=admin_id,
                entity_type="job_posting",
                entity_id=job.id,
                action="admin_update_job_status",
                details={"from": prev_status, "to": status, "reason": reason},
            )
        )
        return job.to_dict(include_company=True)


def delete_job_admin(admin_id: int, job_id: int) -> dict:
    with get_session() as session:
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        info = {"job_id": job.id, "role": job.role, "company_id": job.company_id}
        session.delete(job)
        session.add(
            AuditLog(
                actor_id=admin_id,
                entity_type="job_posting",
                entity_id=info["job_id"],
                action="admin_delete_job",
                details=info,
            )
        )
        return {"deleted": True, **info}


def delete_application_admin(admin_id: int, application_id: int) -> dict:
    with get_session() as session:
        app = session.get(Application, application_id)
        if not app:
            raise NotFoundError("Application not found")
        info = {
            "application_id": app.id,
            "candidate_id": app.candidate_id,
            "job_id": app.job_id,
        }
        session.delete(app)
        session.add(
            AuditLog(
                actor_id=admin_id,
                entity_type="application",
                entity_id=info["application_id"],
                action="admin_delete_application",
                details=info,
            )
        )
        return {"deleted": True, **info}


def list_bulk_import_logs(limit: int = 50) -> list[dict]:
    with get_session() as session:
        logs = session.query(BulkImportJob).order_by(BulkImportJob.created_on.desc()).limit(limit).all()
        return [log.to_dict() for log in logs]


def list_audit_logs(limit: int = 100) -> list[dict]:
    with get_session() as session:
        logs = session.query(AuditLog).order_by(AuditLog.created_on.desc()).limit(limit).all()
        return [log.to_dict() for log in logs]
