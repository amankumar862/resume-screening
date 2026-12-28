from flask import Blueprint, g, jsonify, request, send_file

from middleware.auth_guard import require_role
from middleware.error_handler import ForbiddenError, NotFoundError
from models import CompanyProfile, JobPosting
from providers.db_provider import get_session
from schemas.company_schema import (
    ApplicationStatusUpdateRequest,
    CompanyProfileUpdateRequest,
    JobCreateRequest,
    JobUpdateRequest,
)
from services.batch_scoring_service import run_batch_scoring_for_job
from services.company_service import (
    create_job_posting,
    get_application_resume_file,
    get_company_job_detail,
    get_company_profile,
    get_job_applicants_for_company,
    list_company_jobs,
    update_application_status,
    update_company_profile,
    update_job_posting,
)

company_bp = Blueprint("company", __name__, url_prefix="/api/company")


@company_bp.get("/profile")
@require_role("company")
def get_profile():
    return jsonify(get_company_profile(g.current_user_id)), 200


@company_bp.put("/profile")
@require_role("company")
def put_profile():
    payload = CompanyProfileUpdateRequest.model_validate(request.get_json(silent=True) or {})
    return jsonify(update_company_profile(g.current_user_id, payload)), 200


@company_bp.get("/jobs")
@require_role("company")
def list_jobs():
    return jsonify({"jobs": list_company_jobs(g.current_user_id)}), 200


@company_bp.post("/jobs")
@require_role("company")
def create_job():
    payload = JobCreateRequest.model_validate(request.get_json(silent=True) or {})
    return jsonify({"job": create_job_posting(g.current_user_id, payload)}), 201


@company_bp.get("/jobs/<int:job_id>")
@require_role("company")
def get_job(job_id: int):
    return jsonify({"job": get_company_job_detail(g.current_user_id, job_id)}), 200


@company_bp.put("/jobs/<int:job_id>")
@require_role("company")
def put_job(job_id: int):
    payload = JobUpdateRequest.model_validate(request.get_json(silent=True) or {})
    return jsonify({"job": update_job_posting(g.current_user_id, job_id, payload)}), 200


@company_bp.get("/jobs/<int:job_id>/applicants")
@require_role("company")
def get_applicants(job_id: int):
    eligible_param = request.args.get("eligible")
    eligible_only = None
    if eligible_param == "true":
        eligible_only = True
    elif eligible_param == "false":
        eligible_only = False
    status_filter = request.args.get("status")
    applicants = get_job_applicants_for_company(
        g.current_user_id,
        job_id,
        eligible_only=eligible_only,
        status_filter=status_filter,
    )
    return jsonify({"applicants": applicants}), 200


@company_bp.post("/jobs/<int:job_id>/score")
@require_role("company")
def score_company_job(job_id: int):
    with get_session() as session:
        company = session.query(CompanyProfile).filter_by(user_id=g.current_user_id).first()
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        if not company or job.company_id != company.id:
            raise ForbiddenError("You do not own this job posting")
    result = run_batch_scoring_for_job(job_id, actor_id=g.current_user_id, mark_scored=True)
    return jsonify(result), 200


@company_bp.patch("/applications/<int:application_id>/status")
@require_role("company")
def patch_application_status(application_id: int):
    payload = ApplicationStatusUpdateRequest.model_validate(request.get_json(silent=True) or {})
    updated = update_application_status(g.current_user_id, application_id, payload)
    return jsonify({"application": updated}), 200


@company_bp.get("/applications/<int:application_id>/resume")
@require_role("company")
def get_applicant_resume(application_id: int):
    file_path, file_name, mimetype = get_application_resume_file(g.current_user_id, application_id)
    as_attachment = request.args.get("download") == "1"
    return send_file(
        file_path,
        mimetype=mimetype,
        as_attachment=as_attachment,
        download_name=file_name,
    )
