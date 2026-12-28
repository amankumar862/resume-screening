from flask import Blueprint, g, jsonify, request, send_file

from middleware.auth_guard import require_role
from middleware.error_handler import AppError
from schemas.admin_schema import CompanyVerifyRequest, JobStatusUpdateRequest, UserBanRequest
from schemas.faculty_schema import BulkApplyRequest, StudentJobBanRequest, StudentSemesterUpdateRequest
from services.admin_service import (
    delete_application_admin,
    delete_job_admin,
    delete_user_account,
    get_company_jobs_admin,
    get_student_profile_and_applications,
    list_audit_logs,
    list_bulk_import_logs,
    list_companies,
    list_faculty,
    list_students,
    set_company_verified,
    set_job_status_admin,
    set_user_banned,
)
from services.batch_scoring_service import run_batch_scoring_for_job, score_expired_open_jobs
from services.bulk_import_service import import_candidates_from_file
from services.placement_service import (
    bulk_apply_students_to_job,
    get_job_overview_detail,
    get_student_resume_file,
    list_all_jobs,
    set_student_job_ban,
    update_student_semester,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _parse_optional_int(val: str | None) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except ValueError:
        return None


@admin_bp.post("/candidates/bulk")
@require_role("admin")
def bulk_import_candidates():
    if "file" not in request.files:
        raise AppError("Missing multipart file field 'file'", status_code=400)
    file = request.files["file"]
    if not file.filename:
        raise AppError("No file selected", status_code=400)
    result = import_candidates_from_file(g.current_user_id, file.filename, file.read())
    return jsonify(result), 201


@admin_bp.get("/bulk-imports")
@require_role("admin")
def get_bulk_imports():
    return jsonify({"imports": list_bulk_import_logs()}), 200


@admin_bp.get("/students")
@require_role("admin")
def get_students():
    search = request.args.get("search")
    passout_year = _parse_optional_int(request.args.get("passout_year"))
    semester = _parse_optional_int(request.args.get("semester"))
    department = request.args.get("department")
    ban_raw = request.args.get("job_apply_banned")
    job_apply_banned = True if ban_raw == "true" else False if ban_raw == "false" else None

    students = list_students(
        search=search,
        passout_year=passout_year,
        semester=semester,
        department=department,
        job_apply_banned=job_apply_banned,
    )
    return jsonify({"students": students}), 200


@admin_bp.get("/students/<int:student_id>/applications")
@require_role("admin")
def get_student_applications(student_id: int):
    data = get_student_profile_and_applications(student_id)
    return jsonify(data), 200


@admin_bp.get("/students/<int:student_id>/resume")
@admin_bp.get("/students/<int:student_id>/resumes/<int:doc_id>")
@require_role("admin")
def get_student_resume(student_id: int, doc_id: int | None = None):
    file_path, file_name, mimetype = get_student_resume_file(student_id, doc_id=doc_id)
    as_attachment = request.args.get("download") == "1"
    return send_file(
        file_path,
        mimetype=mimetype,
        as_attachment=as_attachment,
        download_name=file_name,
    )


@admin_bp.patch("/students/<int:student_id>/job-ban")
@require_role("admin")
def toggle_student_job_ban(student_id: int):
    payload = StudentJobBanRequest.model_validate(request.get_json(silent=True) or {})
    student = set_student_job_ban(
        g.current_user_id,
        "admin",
        student_id,
        payload.banned,
        reason=payload.reason,
    )
    return jsonify({"student": student}), 200


@admin_bp.patch("/students/<int:student_id>/semester")
@require_role("admin")
def patch_student_semester(student_id: int):
    payload = StudentSemesterUpdateRequest.model_validate(request.get_json(silent=True) or {})
    student = update_student_semester(
        g.current_user_id,
        "admin",
        student_id,
        semester=payload.semester,
        department=payload.department,
    )
    return jsonify({"student": student}), 200


@admin_bp.get("/faculty")
@require_role("admin")
def get_faculty():
    search = request.args.get("search")
    return jsonify({"faculty": list_faculty(search=search)}), 200


@admin_bp.get("/companies")
@require_role("admin")
def get_companies():
    search = request.args.get("search")
    companies = list_companies(search=search)
    return jsonify({"companies": companies}), 200


@admin_bp.patch("/companies/<int:company_id>/verify")
@require_role("admin")
def verify_company(company_id: int):
    payload = CompanyVerifyRequest.model_validate(request.get_json(silent=True) or {})
    company = set_company_verified(g.current_user_id, company_id, payload.verified)
    return jsonify({"company": company}), 200


@admin_bp.get("/companies/<int:company_id>/jobs")
@require_role("admin")
def get_company_jobs(company_id: int):
    data = get_company_jobs_admin(company_id)
    return jsonify(data), 200


@admin_bp.get("/jobs")
@require_role("admin")
def get_all_jobs():
    search = request.args.get("search")
    status = request.args.get("status")
    company_id = _parse_optional_int(request.args.get("company_id"))
    return jsonify({"jobs": list_all_jobs(search=search, status=status, company_id=company_id)}), 200


@admin_bp.get("/jobs/<int:job_id>")
@require_role("admin")
def get_job_detail(job_id: int):
    return jsonify(get_job_overview_detail(job_id)), 200


@admin_bp.post("/jobs/<int:job_id>/bulk-apply")
@require_role("admin")
def bulk_apply_to_job(job_id: int):
    payload = BulkApplyRequest.model_validate(request.get_json(silent=True) or {})
    result = bulk_apply_students_to_job(
        g.current_user_id,
        "admin",
        job_id,
        student_ids=payload.student_ids,
        semester=payload.semester,
        skip_ineligible=payload.skip_ineligible,
    )
    return jsonify(result), 200


@admin_bp.patch("/jobs/<int:job_id>/status")
@require_role("admin")
def patch_job_status(job_id: int):
    payload = JobStatusUpdateRequest.model_validate(request.get_json(silent=True) or {})
    job = set_job_status_admin(g.current_user_id, job_id, payload.status, reason=payload.reason)
    return jsonify({"job": job}), 200


@admin_bp.delete("/jobs/<int:job_id>")
@require_role("admin")
def delete_job(job_id: int):
    result = delete_job_admin(g.current_user_id, job_id)
    return jsonify(result), 200


@admin_bp.post("/jobs/<int:job_id>/score")
@require_role("admin")
def trigger_job_scoring(job_id: int):
    result = run_batch_scoring_for_job(job_id, actor_id=g.current_user_id, mark_scored=True)
    return jsonify(result), 200


@admin_bp.post("/jobs/score-expired")
@require_role("admin")
def trigger_expired_scoring():
    results = score_expired_open_jobs()
    return jsonify({"scored_jobs": results}), 200


@admin_bp.patch("/users/<int:user_id>/ban")
@require_role("admin")
def ban_or_unban_user(user_id: int):
    payload = UserBanRequest.model_validate(request.get_json(silent=True) or {})
    user = set_user_banned(g.current_user_id, user_id, payload.banned, reason=payload.reason)
    return jsonify({"user": user}), 200


@admin_bp.delete("/users/<int:user_id>")
@require_role("admin")
def delete_user(user_id: int):
    result = delete_user_account(g.current_user_id, user_id)
    return jsonify(result), 200


@admin_bp.delete("/applications/<int:application_id>")
@require_role("admin")
def delete_application(application_id: int):
    result = delete_application_admin(g.current_user_id, application_id)
    return jsonify(result), 200


@admin_bp.get("/audit-logs")
@require_role("admin")
def get_audit_logs():
    return jsonify({"logs": list_audit_logs()}), 200
