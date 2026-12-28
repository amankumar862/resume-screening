import secrets
import bcrypt
from flask_jwt_extended import create_access_token

from middleware.error_handler import AppError, ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from models import AuditLog, CandidateProfile, CompanyProfile, FacultyProfile, User
from providers.db_provider import get_session, upsert_pii_vault
from schemas.auth_schema import ActivateAccountRequest, LoginRequest, RegisterRequest


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _issue_token(user: User) -> str:
    return create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "email": user.email},
    )


def register_user(payload: RegisterRequest) -> dict:
    email = payload.email.strip().lower()
    with get_session() as session:
        existing = session.query(User).filter_by(email=email).first()
        if existing:
            raise ConflictError("An account with this email already exists")

        user = User(
            email=email,
            password_hash=hash_password(payload.password),
            role=payload.role,
            is_active=True,
        )
        session.add(user)
        session.flush()

        if payload.role == "candidate":
            profile = CandidateProfile(
                user_id=user.id,
                usn=payload.usn,
                semester=payload.semester,
                department=payload.department,
                college=payload.college,
            )
            session.add(profile)
            session.flush()
            upsert_pii_vault(
                session,
                profile.id,
                name=payload.name,
                email=email,
            )
        elif payload.role == "company":
            company = CompanyProfile(
                user_id=user.id,
                company_name=payload.company_name or payload.name or email.split("@")[0],
            )
            session.add(company)
            session.flush()
        session.add(
            AuditLog(
                actor_id=user.id,
                entity_type="user",
                entity_id=user.id,
                action="register",
                details={"role": user.role},
            )
        )

        token = _issue_token(user)
        return {"access_token": token, "user": user.to_dict()}


def provision_admin_account(email: str, password: str) -> dict:
    """Create an administrator from the trusted local provisioning command only."""
    email = email.strip().lower()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1] or len(email) > 255:
        raise AppError("A valid administrator email address is required", status_code=400)
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise AppError("Administrator passwords must be at least 12 characters and no more than 72 bytes", status_code=400)

    with get_session() as session:
        existing = session.query(User).filter_by(email=email).first()
        if existing:
            raise ConflictError("An account with this email already exists")
        user = User(
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        session.add(user)
        session.flush()
        session.add(
            AuditLog(
                actor_id=None,
                entity_type="user",
                entity_id=user.id,
                action="provision_admin",
            )
        )
        return user.to_dict()


def provision_faculty_account(
    email: str,
    password: str,
    *,
    name: str,
    employee_id: str | None = None,
    college: str | None = None,
    department: str | None = None,
    designation: str | None = None,
) -> dict:
    """Create a faculty account from trusted institution-side provisioning only."""
    email = email.strip().lower()
    employee_id = employee_id.strip() if employee_id else None
    name = name.strip()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1] or len(email) > 255:
        raise AppError("A valid faculty email address is required", status_code=400)
    if not name or len(name) > 255:
        raise AppError("A faculty name is required", status_code=400)
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise AppError("Faculty passwords must be at least 12 characters and no more than 72 bytes", status_code=400)
    if employee_id and len(employee_id) > 64:
        raise AppError("Employee IDs must be no more than 64 characters", status_code=400)

    with get_session() as session:
        if session.query(User).filter_by(email=email).first():
            raise ConflictError("An account with this email already exists")
        if employee_id and session.query(FacultyProfile).filter_by(employee_id=employee_id).first():
            raise ConflictError("Another faculty account already uses this employee ID")
        user = User(
            email=email,
            password_hash=hash_password(password),
            role="faculty",
            is_active=True,
        )
        session.add(user)
        session.flush()
        faculty = FacultyProfile(
            user_id=user.id,
            name=name,
            employee_id=employee_id,
            college=college.strip() or None if college else None,
            department=department.strip() or None if department else None,
            designation=designation.strip() or None if designation else None,
        )
        session.add(faculty)
        session.flush()
        session.add(
            AuditLog(
                actor_id=None,
                entity_type="faculty",
                entity_id=faculty.id,
                action="provision_faculty",
            )
        )
        return user.to_dict()


def login_user(payload: LoginRequest) -> dict:
    email = payload.email.strip().lower()
    with get_session() as session:
        user = session.query(User).filter_by(email=email).first()
        if not user or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")
        if user.is_banned:
            reason = f": {user.ban_reason}" if user.ban_reason else ""
            raise ForbiddenError(f"Your account has been banned by an administrator{reason}")
        if not user.is_active:
            raise UnauthorizedError("Account is pending activation. Use your invite token to activate.")

        token = _issue_token(user)
        return {"access_token": token, "user": user.to_dict()}


def activate_bulk_account(payload: ActivateAccountRequest) -> dict:
    email = payload.email.strip().lower()
    with get_session() as session:
        user = session.query(User).filter_by(email=email).first()
        if not user:
            raise NotFoundError("Account not found")
        if not user.activation_token or not secrets.compare_digest(
            user.activation_token, payload.activation_token.strip()
        ):
            raise UnauthorizedError("Invalid activation token")

        user.password_hash = hash_password(payload.password)
        user.is_active = True
        user.activation_token = None
        session.add(
            AuditLog(
                actor_id=user.id,
                entity_type="user",
                entity_id=user.id,
                action="activate_account",
            )
        )
        token = _issue_token(user)
        return {"access_token": token, "user": user.to_dict()}


def get_current_user_details(user_id: int) -> dict:
    with get_session() as session:
        user = session.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")
        data = user.to_dict()
        if user.role == "candidate" and user.candidate_profile:
            cp = user.candidate_profile
            data["candidate_id"] = cp.id
            data["name"] = cp.pii_vault.name if cp.pii_vault else None
            data["semester"] = cp.semester
            data["department"] = cp.department
            data["job_apply_banned"] = cp.job_apply_banned
            data["job_ban_reason"] = cp.job_ban_reason
        elif user.role == "company" and user.company_profile:
            data["company_id"] = user.company_profile.id
            data["company_name"] = user.company_profile.company_name
        elif user.role == "faculty" and user.faculty_profile:
            fp = user.faculty_profile
            data["faculty_id"] = fp.id
            data["name"] = fp.name
            data["college"] = fp.college
            data["department"] = fp.department
            data["designation"] = fp.designation
        return data
