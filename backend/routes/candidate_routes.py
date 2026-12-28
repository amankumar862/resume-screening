from flask import Blueprint, g, jsonify, request

from middleware.auth_guard import require_role
from middleware.error_handler import AppError
from schemas.candidate_schema import ApplyJobRequest, CandidateProfileUpdateRequest
from services.candidate_service import (
    apply_to_job,
    get_candidate_applications,
    get_candidate_profile,
    list_jobs_for_candidate,
    update_candidate_profile,
    upload_and_parse_resume,
)

candidate_bp = Blueprint("candidate", __name__, url_prefix="/api")


@candidate_bp.get("/jobs")
@require_role("candidate")
def get_open_jobs():
    search = request.args.get("search")
    company_id_raw = request.args.get("company_id")
    company_id = int(company_id_raw) if company_id_raw and company_id_raw.isdigit() else None
    jobs = list_jobs_for_candidate(g.current_user_id, search=search, company_id=company_id)
    return jsonify({"jobs": jobs}), 200


@candidate_bp.post("/jobs/<int:job_id>/apply")
@require_role("candidate")
def apply_job(job_id: int):
    payload = ApplyJobRequest.model_validate(request.get_json(silent=True) or {})
    application = apply_to_job(g.current_user_id, job_id, resume_id=payload.resume_id)
    return jsonify({"application": application}), 201


@candidate_bp.post("/candidate/resume")
@require_role("candidate")
def upload_resume():
    if "file" not in request.files:
        raise AppError("Missing multipart file field 'file'", status_code=400)
    file = request.files["file"]
    if not file.filename:
        raise AppError("No file selected", status_code=400)
    file_bytes = file.read()
    result = upload_and_parse_resume(g.current_user_id, file.filename, file_bytes)
    return jsonify(result), 201


@candidate_bp.get("/candidate/profile")
@require_role("candidate")
def get_profile():
    profile = get_candidate_profile(g.current_user_id)
    return jsonify(profile), 200


@candidate_bp.put("/candidate/profile")
@require_role("candidate")
def update_profile():
    payload = CandidateProfileUpdateRequest.model_validate(request.get_json(silent=True) or {})
    profile = update_candidate_profile(g.current_user_id, payload)
    return jsonify(profile), 200


@candidate_bp.get("/candidate/applications")
@require_role("candidate")
def get_applications():
    apps = get_candidate_applications(g.current_user_id)
    return jsonify({"applications": apps}), 200
