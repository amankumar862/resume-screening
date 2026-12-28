from contextlib import contextmanager
from typing import Iterator, Optional
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from config import Config
from models import Base, PIIVault

_engine = None
_SessionLocal = None


def get_engine(database_url: Optional[str] = None):
    global _engine, _SessionLocal
    url = database_url or Config.DATABASE_URL
    if _engine is None or (database_url and str(_engine.url) != url):
        connect_args = {"check_same_thread": False, "timeout": 30} if url.startswith("sqlite") else {}
        _engine = create_engine(url, connect_args=connect_args, future=True)
        if url.startswith("sqlite"):
            @event.listens_for(_engine, "connect")
            def _enable_sqlite_fk(dbapi_connection, _connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return _engine


def _run_lightweight_migrations(engine) -> None:
    """Safely add new columns to existing tables when upgrading an existing database."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    migrations = {
        "login": [
            ("is_banned", "BOOLEAN NOT NULL DEFAULT 0"),
            ("ban_reason", "VARCHAR(255)"),
        ],
        "candidate": [
            ("department", "VARCHAR(128)"),
            ("semester", "INTEGER"),
            ("job_apply_banned", "BOOLEAN NOT NULL DEFAULT 0"),
            ("job_ban_reason", "VARCHAR(255)"),
            ("job_banned_by", "INTEGER"),
            ("job_banned_at", "DATETIME"),
        ],
        "application": [
            ("profile_snapshot", "JSON"),
            ("applied_by_user_id", "INTEGER"),
            ("applied_by_role", "VARCHAR(32)"),
        ],
        "job_posting": [
            ("scoring_locked_at", "DATETIME"),
            ("scoring_lock_token", "VARCHAR(64)"),
            ("scoring_attempts", "INTEGER NOT NULL DEFAULT 0"),
            ("scoring_next_attempt_at", "DATETIME"),
            ("scoring_last_error", "TEXT"),
        ],
    }

    with engine.begin() as conn:
        for table_name, columns in migrations.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, col_ddl in columns:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))


def init_db(database_url: Optional[str] = None) -> None:
    engine = get_engine(database_url)
    Base.metadata.create_all(bind=engine)
    _run_lightweight_migrations(engine)


def reset_engine() -> None:
    """Dispose current engine (used in test isolation)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


@contextmanager
def get_session() -> Iterator[Session]:
    if _SessionLocal is None:
        get_engine()
    session: Session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ---- Isolated PIIVault Encryption & Accessors ----

def _get_fernet() -> Optional[Fernet]:
    key = Config.PII_VAULT_KEY
    if not key:
        return None
    try:
        return Fernet(key.encode("utf-8") if isinstance(key, str) else key)
    except Exception:
        return None


def _encrypt_field(value: Optional[str]) -> Optional[str]:
    if not value:
        return value
    f = _get_fernet()
    if not f:
        return value
    return "enc:" + f.encrypt(value.encode("utf-8")).decode("utf-8")


def _decrypt_field(value: Optional[str]) -> Optional[str]:
    if not value or not value.startswith("enc:"):
        return value
    f = _get_fernet()
    if not f:
        return value
    try:
        return f.decrypt(value[4:].encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return value


def encode_pii_snapshot(pii: dict) -> dict:
    """Apply the configured at-rest encryption policy to PII stored in an application snapshot."""
    snapshot = dict(pii)
    for field in ("phone", "email"):
        value = snapshot.get(field)
        if value and not value.startswith("enc:"):
            snapshot[field] = _encrypt_field(value)
    return snapshot


def decode_pii_snapshot(pii: dict | None) -> dict:
    snapshot = dict(pii or {})
    for field in ("phone", "email"):
        snapshot[field] = _decrypt_field(snapshot.get(field))
    return snapshot


def upsert_pii_vault(
    session: Session,
    candidate_id: int,
    *,
    name: Optional[str] = None,
    phone: Optional[str] = None,
    email: Optional[str] = None,
    github_url: Optional[str] = None,
    linkedin_url: Optional[str] = None,
    other_urls: Optional[list[str]] = None,
) -> PIIVault:
    """Insert or update isolated PIIVault record without touching LLM-facing models."""
    vault = session.query(PIIVault).filter_by(candidate_id=candidate_id).first()
    if not vault:
        vault = PIIVault(candidate_id=candidate_id)
        session.add(vault)

    if name is not None:
        vault.name = name
    if phone is not None:
        vault.phone = _encrypt_field(phone)
    if email is not None:
        vault.email = _encrypt_field(email)
    if github_url is not None:
        vault.github_url = github_url
    if linkedin_url is not None:
        vault.linkedin_url = linkedin_url
    if other_urls is not None:
        vault.other_urls = other_urls

    session.flush()
    return vault


def read_pii_vault(session: Session, candidate_id: int) -> dict:
    """Read and decrypt isolated PIIVault fields for authorized views or GitHub extraction."""
    vault = session.query(PIIVault).filter_by(candidate_id=candidate_id).first()
    if not vault:
        return {
            "candidate_id": candidate_id,
            "name": None,
            "phone": None,
            "email": None,
            "github_url": None,
            "linkedin_url": None,
            "other_urls": [],
        }
    return {
        "id": vault.id,
        "candidate_id": vault.candidate_id,
        "name": vault.name,
        "phone": _decrypt_field(vault.phone),
        "email": _decrypt_field(vault.email),
        "github_url": vault.github_url,
        "linkedin_url": vault.linkedin_url,
        "other_urls": vault.other_urls or [],
        "updated_at": vault.updated_at.isoformat() if vault.updated_at else None,
    }
