from flask import Blueprint, g, jsonify, request, send_file

from middleware.auth_guard import require_role
from schemas.faculty_schema import (
    BulkApplyRequest,
    FacultyProfileUpdateRequest,
    StudentJobBanRequest,
    StudentSemesterUpdateRequest,
)
from services.faculty_service import get_faculty_profile, update_faculty_profile
from services.placement_service import (
    bulk_apply_students_to_job,
    get_job_overview_detail,
    get_student_full_details,
    get_student_resume_file,
    list_all_jobs,
    list_students_directory,
    set_student_job_ban,
    update_student_semester,
)

faculty_bp = Blueprint("faculty", __name__, url_prefix="/api/faculty")


def _parse_optional_int(val: str | None) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except ValueError:
        return None


@faculty_bp.get("/profile")
@require_role("faculty")
def get_profile():
    return jsonify(get_faculty_profile(g.current_user_id)), 200


@faculty_bp.put("/profile")
@require_role("faculty")
def put_profile():
    payload = FacultyProfileUpdateRequest.model_validate(request.get_json(silent=True) or {})
    return jsonify(update_faculty_profile(g.current_user_id, payload)), 200


@faculty_bp.get("/students")
@require_role("faculty")
def get_students():
    search = request.args.get("search")
    passout_year = _parse_optional_int(request.args.get("passout_year"))
    semester = _parse_optional_int(request.args.get("semester"))
    department = request.args.get("department")
    ban_raw = request.args.get("job_apply_banned")
    job_apply_banned = True if ban_raw == "true" else False if ban_raw == "false" else None

    students = list_students_directory(
        search=search,
        passout_year=passout_year,
        semester=semester,
        department=department,
        job_apply_banned=job_apply_banned,
    )
    return jsonify({"students": students}), 200


@faculty_bp.get("/students/<int:student_id>")
@require_role("faculty")
def get_student_detail(student_id: int):
    return jsonify(get_student_full_details(student_id)), 200


@faculty_bp.get("/students/<int:student_id>/resume")
@faculty_bp.get("/students/<int:student_id>/resumes/<int:doc_id>")
@require_role("faculty")
def get_student_resume(student_id: int, doc_id: int | None = None):
    file_path, file_name, mimetype = get_student_resume_file(student_id, doc_id=doc_id)
    as_attachment = request.args.get("download") == "1"
    return send_file(
        file_path,
        mimetype=mimetype,
        as_attachment=as_attachment,
        download_name=file_name,
    )


@faculty_bp.patch("/students/<int:student_id>/job-ban")
@require_role("faculty")
def toggle_student_job_ban(student_id: int):
    payload = StudentJobBanRequest.model_validate(request.get_json(silent=True) or {})
    student = set_student_job_ban(
        g.current_user_id,
        "faculty",
        student_id,
        payload.banned,
        reason=payload.reason,
    )
    return jsonify({"student": student}), 200


@faculty_bp.patch("/students/<int:student_id>/semester")
@require_role("faculty")
def patch_student_semester(student_id: int):
    payload = StudentSemesterUpdateRequest.model_validate(request.get_json(silent=True) or {})
    student = update_student_semester(
        g.current_user_id,
        "faculty",
        student_id,
        semester=payload.semester,
        department=payload.department,
    )
    return jsonify({"student": student}), 200


@faculty_bp.get("/jobs")
@require_role("faculty")
def get_all_jobs():
    search = request.args.get("search")
    status = request.args.get("status")
    company_id = _parse_optional_int(request.args.get("company_id"))
    jobs = list_all_jobs(search=search, status=status, company_id=company_id)
    return jsonify({"jobs": jobs}), 200


@faculty_bp.get("/jobs/<int:job_id>")
@require_role("faculty")
def get_job_detail(job_id: int):
    return jsonify(get_job_overview_detail(job_id)), 200


@faculty_bp.post("/jobs/<int:job_id>/bulk-apply")
@require_role("faculty")
def bulk_apply_to_job(job_id: int):
    payload = BulkApplyRequest.model_validate(request.get_json(silent=True) or {})
    result = bulk_apply_students_to_job(
        g.current_user_id,
        "faculty",
        job_id,
        student_ids=payload.student_ids,
        semester=payload.semester,
        skip_ineligible=payload.skip_ineligible,
    )
    return jsonify(result), 200
