import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Typed configuration loader for the resume screening backend."""

    BASE_DIR: Path = BASE_DIR
    ENV: str = os.getenv("FLASK_ENV", "development")
    DEBUG: bool = ENV == "development"

    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret-key-change-in-production")
    JWT_ACCESS_TOKEN_EXPIRES: timedelta = timedelta(hours=int(os.getenv("JWT_EXPIRES_HOURS", "24")))

    EXPIRED_JOB_SCORER_ENABLED: bool = os.getenv("EXPIRED_JOB_SCORER_ENABLED", "true").strip().lower() in {
        "1", "true", "yes", "on"
    }
    EXPIRED_JOB_SCORER_INTERVAL_SECONDS: int = max(1, int(os.getenv("EXPIRED_JOB_SCORER_INTERVAL_SECONDS", "60")))
    EXPIRED_JOB_SCORER_LEASE_SECONDS: int = max(60, int(os.getenv("EXPIRED_JOB_SCORER_LEASE_SECONDS", "900")))
    EXPIRED_JOB_SCORER_RETRY_BASE_SECONDS: int = max(
        1, int(os.getenv("EXPIRED_JOB_SCORER_RETRY_BASE_SECONDS", "60"))
    )
    EXPIRED_JOB_SCORER_RETRY_MAX_SECONDS: int = max(
        EXPIRED_JOB_SCORER_RETRY_BASE_SECONDS,
        int(os.getenv("EXPIRED_JOB_SCORER_RETRY_MAX_SECONDS", "3600")),
    )

    # Optional Fernet key (base64 32-byte) for encrypting sensitive fields in PIIVault
    PII_VAULT_KEY: str = os.getenv("PII_VAULT_KEY", "")

    # Demo mode always uses its own database and uploads, so sample data never mixes with real records.
    DEMO_MODE: bool = os.getenv("DEMO_MODE", "").strip().lower() in {"1", "true", "yes", "on"}
    DEMO_DIR: Path = BASE_DIR / "demo_data"
    API_PORT: int = int(os.getenv("API_PORT", "5000"))

    # Database
    DATABASE_URL: str = (
        f"sqlite:///{(DEMO_DIR / 'demo.db').as_posix()}"
        if DEMO_MODE
        else os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'resume_screening.db').as_posix()}")
    )

    # Storage
    UPLOAD_DIR: Path = DEMO_DIR / "uploads" if DEMO_MODE else Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
    if not UPLOAD_DIR.is_absolute():
        UPLOAD_DIR = BASE_DIR / UPLOAD_DIR

    # LLM Providers
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL: str = os.getenv("OPENROUTER_MODEL", "openrouter/free")

    # GitHub
    GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN") or ""

    # Embeddings & Hybrid Scoring
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-mpnet-base-v2")
    EMBEDDING_FALLBACK_MODEL: str = os.getenv(
        "EMBEDDING_FALLBACK_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    EMBEDDING_CHUNK_WORDS: int = int(os.getenv("EMBEDDING_CHUNK_WORDS", "260"))
    EMBEDDING_CHUNK_OVERLAP: int = int(os.getenv("EMBEDDING_CHUNK_OVERLAP", "40"))

    HYBRID_WEIGHT_BM25: float = float(os.getenv("HYBRID_WEIGHT_BM25", "0.5"))
    HYBRID_WEIGHT_COSINE: float = float(os.getenv("HYBRID_WEIGHT_COSINE", "0.5"))

    # The demo runs offline: no language model, no GitHub calls and the small built-in embedding.
    # Blank environment variables can't express this, because Windows drops them for child processes.
    if DEMO_MODE:
        GROQ_API_KEY = OPENROUTER_API_KEY = GITHUB_TOKEN = ""
        EMBEDDING_MODEL = EMBEDDING_FALLBACK_MODEL = ""

    # CORS
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    ]
    MAX_CONTENT_LENGTH: int = 16 * 1024 * 1024  # 16 MB
