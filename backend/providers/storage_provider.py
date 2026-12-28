import uuid
from pathlib import Path
from werkzeug.utils import secure_filename

from config import Config


class StorageProvider:
    """Local filesystem storage provider for uploaded resumes and admin import files."""

    def __init__(self, base_dir: Path | None = None):
        self.base_dir = Path(base_dir or Config.UPLOAD_DIR)
        self.resumes_dir = self.base_dir / "resumes"
        self.imports_dir = self.base_dir / "imports"
        self.resumes_dir.mkdir(parents=True, exist_ok=True)
        self.imports_dir.mkdir(parents=True, exist_ok=True)

    def save_resume(self, candidate_id: int, filename: str, content: bytes) -> str:
        safe_name = secure_filename(filename) or "resume.pdf"
        unique_name = f"cand_{candidate_id}_{uuid.uuid4().hex[:12]}_{safe_name}"
        target = self.resumes_dir / unique_name
        target.write_bytes(content)
        return str(target)

    def save_import_file(self, admin_id: int, filename: str, content: bytes) -> str:
        safe_name = secure_filename(filename) or "import.csv"
        unique_name = f"admin_{admin_id}_{uuid.uuid4().hex[:12]}_{safe_name}"
        target = self.imports_dir / unique_name
        target.write_bytes(content)
        return str(target)

    def read_bytes(self, stored_path: str) -> bytes:
        return Path(stored_path).read_bytes()
