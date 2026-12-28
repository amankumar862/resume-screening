from middleware.error_handler import ConflictError, NotFoundError
from models import AuditLog, FacultyProfile
from providers.db_provider import get_session
from schemas.faculty_schema import FacultyProfileUpdateRequest


def _get_faculty_for_user(session, user_id: int) -> FacultyProfile:
    faculty = session.query(FacultyProfile).filter_by(user_id=user_id).first()
    if not faculty:
        raise NotFoundError("Faculty profile not found")
    return faculty


def get_faculty_profile(user_id: int) -> dict:
    with get_session() as session:
        faculty = _get_faculty_for_user(session, user_id)
        data = faculty.to_dict()
        data["email"] = faculty.user.email if faculty.user else None
        return data


def update_faculty_profile(user_id: int, payload: FacultyProfileUpdateRequest) -> dict:
    with get_session() as session:
        faculty = _get_faculty_for_user(session, user_id)

        if payload.employee_id is not None:
            cleaned_emp = payload.employee_id.strip() or None
            if cleaned_emp and cleaned_emp != faculty.employee_id:
                existing = (
                    session.query(FacultyProfile)
                    .filter(FacultyProfile.employee_id == cleaned_emp, FacultyProfile.id != faculty.id)
                    .first()
                )
                if existing:
                    raise ConflictError("Another faculty account already uses this employee ID")
            faculty.employee_id = cleaned_emp

        if payload.name is not None:
            faculty.name = payload.name.strip() or None
        if payload.college is not None:
            faculty.college = payload.college.strip() or None
        if payload.department is not None:
            faculty.department = payload.department.strip() or None
        if payload.designation is not None:
            faculty.designation = payload.designation.strip() or None
        if payload.phone is not None:
            faculty.phone = payload.phone.strip() or None

        session.add(
            AuditLog(
                actor_id=user_id,
                entity_type="faculty",
                entity_id=faculty.id,
                action="update_faculty_profile",
            )
        )
        data = faculty.to_dict()
        data["email"] = faculty.user.email if faculty.user else None
        return data
