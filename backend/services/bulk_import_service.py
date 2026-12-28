import io
import secrets
from pathlib import Path
import pandas as pd

from middleware.error_handler import AppError
from models import AuditLog, BulkImportJob, CandidateProfile, User
from providers.db_provider import get_session, upsert_pii_vault
from providers.storage_provider import StorageProvider
from services.auth_service import hash_password


def _parse_list_cell(val) -> list[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return []
    text = str(val).strip()
    if not text:
        return []
    return [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]


def _clean_str(val) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    return s if s else None


def _clean_float(val) -> float | None:
    if val is None or (isinstance(val, float) and pd.isna(val)) or str(val).strip() == "":
        return None
    return float(val)


def _clean_int(val) -> int | None:
    if val is None or (isinstance(val, float) and pd.isna(val)) or str(val).strip() == "":
        return None
    return int(float(val))


def import_candidates_from_file(admin_id: int, filename: str, file_bytes: bytes) -> dict:
    if not file_bytes:
        raise AppError("Uploaded CSV/Excel file is empty", status_code=400)

    ext = Path(filename or "").suffix.lower()
    try:
        if ext == ".csv":
            df = pd.read_csv(io.BytesIO(file_bytes))
        elif ext in {".xlsx", ".xls"}:
            df = pd.read_excel(io.BytesIO(file_bytes))
        else:
            raise AppError("Unsupported file format. Please upload .csv or .xlsx", status_code=400)
    except AppError:
        raise
    except Exception as exc:
        raise AppError(f"Failed to parse spreadsheet: {exc}", status_code=400)

    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    if "email" not in df.columns:
        raise AppError("Missing required column: 'email'", status_code=400)

    storage = StorageProvider()
    storage.save_import_file(admin_id, filename, file_bytes)

    total_rows = len(df)
    created_count = 0
    failed_rows = 0
    errors: list[dict] = []
    invites: list[dict] = []

    with get_session() as session:
        for idx, row in df.iterrows():
            row_num = int(idx) + 2  # 1-indexed + header
            email = _clean_str(row.get("email"))
            if not email or "@" not in email:
                failed_rows += 1
                errors.append({"row": row_num, "email": email, "error": "Invalid or missing email"})
                continue

            email = email.lower()
            if session.query(User).filter_by(email=email).first():
                failed_rows += 1
                errors.append({"row": row_num, "email": email, "error": "Email already registered"})
                continue

            usn = _clean_str(row.get("usn"))
            if usn and session.query(CandidateProfile).filter_by(usn=usn).first():
                failed_rows += 1
                errors.append({"row": row_num, "email": email, "error": f"Duplicate USN '{usn}'"})
                continue

            try:
                cgpa = _clean_float(row.get("cgpa"))
                passout_year = _clean_int(row.get("passout_year"))
                semester = _clean_int(row.get("semester"))
                exp_years = _clean_float(row.get("experience_years")) or 0.0
            except ValueError:
                failed_rows += 1
                errors.append({"row": row_num, "email": email, "error": "Invalid numeric value in cgpa/year/semester/experience"})
                continue

            raw_password = _clean_str(row.get("password"))
            if raw_password:
                user = User(
                    email=email,
                    password_hash=hash_password(raw_password),
                    role="candidate",
                    is_active=True,
                    activation_token=None,
                )
                activation_token = None
            else:
                activation_token = secrets.token_urlsafe(12)
                user = User(
                    email=email,
                    password_hash=hash_password(secrets.token_urlsafe(16)),
                    role="candidate",
                    is_active=False,
                    activation_token=activation_token,
                )

            session.add(user)
            session.flush()

            profile = CandidateProfile(
                user_id=user.id,
                usn=usn,
                college=_clean_str(row.get("college")),
                department=_clean_str(row.get("department")),
                semester=semester,
                cgpa=cgpa,
                passout_year=passout_year,
                experience_years=exp_years,
                skills=_parse_list_cell(row.get("skills")),
                programming_languages=_parse_list_cell(row.get("programming_languages")),
            )
            session.add(profile)
            session.flush()

            upsert_pii_vault(
                session,
                profile.id,
                name=_clean_str(row.get("name")),
                phone=_clean_str(row.get("phone")),
                email=email,
                github_url=_clean_str(row.get("github_url")),
                linkedin_url=_clean_str(row.get("linkedin_url")),
            )

            created_count += 1
            invites.append(
                {
                    "user_id": user.id,
                    "candidate_id": profile.id,
                    "email": email,
                    "usn": usn,
                    "is_active": user.is_active,
                    "activation_token": activation_token,
                }
            )

        job_log = BulkImportJob(
            admin_id=admin_id,
            file_name=filename,
            total_rows=total_rows,
            created_count=created_count,
            failed_rows=failed_rows,
            errors=errors,
        )
        session.add(job_log)
        session.flush()

        session.add(
            AuditLog(
                actor_id=admin_id,
                entity_type="bulk_import_log",
                entity_id=job_log.id,
                action="bulk_import_candidates",
                details={
                    "file_name": filename,
                    "total_rows": total_rows,
                    "created_count": created_count,
                    "failed_rows": failed_rows,
                },
            )
        )

        result = job_log.to_dict()
        result["invites"] = invites
        return result
