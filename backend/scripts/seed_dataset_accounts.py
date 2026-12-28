import argparse
import logging
import re
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from graph.utils.text_utils import extract_text_from_bytes  # noqa: E402
from models import AuditLog, CandidateProfile, Document, User  # noqa: E402
from providers.db_provider import get_session, init_db, upsert_pii_vault  # noqa: E402
from providers.storage_provider import StorageProvider  # noqa: E402
from services.auth_service import hash_password  # noqa: E402
from services.candidate_service import upload_and_parse_resume  # noqa: E402

logger = logging.getLogger("seed_dataset_accounts")


def setup_logging(verbose: bool = False, log_file: Path | None = None) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    handlers: list[logging.Handler] = []
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)
    handlers.append(stdout_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)
    for h in handlers:
        root.addHandler(h)

    # Reconfigure stdout to line-buffered when possible so logs appear immediately
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass


def folder_domain_token(folder_name: str) -> str:
    """Take only the first token before a space and sanitize for an email domain."""
    first_part = folder_name.strip().split()[0] if folder_name.strip() else "general"
    cleaned = re.sub(r"[^a-zA-Z0-9-]", "", first_part).lower()
    return cleaned or "general"


def list_resume_folders(dataset_root: Path) -> list[Path]:
    if not dataset_root.is_dir():
        raise FileNotFoundError(f"Dataset folder not found: {dataset_root}")
    return sorted([p for p in dataset_root.iterdir() if p.is_dir()], key=lambda p: p.name.lower())


def top_resumes_in_folder(folder: Path, limit: int = 3) -> list[Path]:
    files = [
        p
        for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in {".pdf", ".docx", ".doc", ".txt"}
    ]
    files.sort(key=lambda p: p.name.lower())
    return files[:limit]


def first_name_label(folder_name: str) -> str:
    parts = folder_name.strip().split()
    return parts[0] if parts else "General"


def _cleanup_duplicate_docs(session, profile: CandidateProfile, keep_doc_id: int | None) -> None:
    docs = session.query(Document).filter_by(candidate_id=profile.id).order_by(Document.id.desc()).all()
    if keep_doc_id is None and docs:
        keep_doc_id = docs[0].id
    removed = 0
    for doc in docs:
        if doc.id != keep_doc_id and not (doc.extracted_text or "").strip():
            session.delete(doc)
            removed += 1
    if removed:
        logger.debug("Cleaned up %d empty stub document(s) for candidate_id=%s", removed, profile.id)
    if keep_doc_id is not None:
        profile.default_resume_id = keep_doc_id


def _needs_parse(user_id: int, reparse_all: bool, reparse_empty: bool) -> tuple[bool, str]:
    if reparse_all:
        return True, "reparse_all=True"
    with get_session() as session:
        profile = session.query(CandidateProfile).filter_by(user_id=user_id).first()
        if not profile:
            return True, "missing_profile"
        docs = session.query(Document).filter_by(candidate_id=profile.id).all()
        if not docs:
            return True, "no_documents"
        has_parsed = any((d.extracted_text or "").strip() and bool(d.parsed_data) for d in docs)
        if has_parsed:
            return False, "already_parsed"
        if reparse_empty:
            return True, "empty_or_unparsed_doc"
        return False, "reparse_empty=False"


def seed_accounts(
    dataset_root: Path,
    limit_per_folder: int = 3,
    parse_resumes: bool = True,
    allow_empty_parse: bool = False,
    reparse_empty: bool = True,
    reparse_all: bool = False,
    folder_sleep_seconds: float = 3.0,
    item_sleep_seconds: float = 0.0,
    dry_run: bool = False,
) -> None:
    run_start = time.monotonic()
    logger.info(
        "Starting seed | dataset=%s | limit=%d | parse=%s | reparse_all=%s | folder_sleep=%.1fs | item_sleep=%.1fs | dry_run=%s",
        dataset_root,
        limit_per_folder,
        parse_resumes,
        reparse_all,
        folder_sleep_seconds,
        item_sleep_seconds,
        dry_run,
    )

    init_db()
    storage = StorageProvider()
    folders = list_resume_folders(dataset_root)
    logger.info("Found %d resume folder(s)", len(folders))

    created_count = 0
    parsed_count = 0
    skipped_existing = 0
    skipped_already_parsed = 0
    failed_count = 0

    for folder_idx, folder in enumerate(folders, start=1):
        folder_start = time.monotonic()
        domain_token = folder_domain_token(folder.name)
        resumes = top_resumes_in_folder(folder, limit=limit_per_folder)
        folder_did_parse = False

        logger.info(
            "[Folder %d/%d] '%s' -> domain '%s' (%d resume(s))",
            folder_idx,
            len(folders),
            folder.name,
            domain_token,
            len(resumes),
        )

        for idx, resume_path in enumerate(resumes, start=1):
            email = f"studen{idx}@{domain_token}.com"
            password = f"Student@{idx}"
            item_start = time.monotonic()

            if dry_run:
                logger.info("  [DRY-RUN %d/%d] %s | %s | %s", idx, len(resumes), email, password, resume_path.name)
                continue

            file_bytes = resume_path.read_bytes()
            logger.info("  [%d/%d] %s (%s, %d bytes) - extracting text/OCR...", idx, len(resumes), email, resume_path.name, len(file_bytes))

            extracted_preview = ""
            if parse_resumes:
                ocr_start = time.monotonic()
                extracted_preview = extract_text_from_bytes(resume_path.name, file_bytes)
                logger.info(
                    "  [%d/%d] %s - text extraction finished in %.2fs (%d chars)",
                    idx,
                    len(resumes),
                    email,
                    time.monotonic() - ocr_start,
                    len(extracted_preview),
                )
                if not extracted_preview.strip() and not allow_empty_parse:
                    failed_count += 1
                    logger.warning("  [SKIP-CREATE] %s (%s): no readable text even after OCR", email, resume_path.name)
                    continue

            with get_session() as session:
                user = session.query(User).filter_by(email=email).first()
                if user:
                    skipped_existing += 1
                    profile = session.query(CandidateProfile).filter_by(user_id=user.id).first()
                    if profile:
                        _cleanup_duplicate_docs(session, profile, profile.default_resume_id)
                    user_id = user.id
                    logger.debug("  [%d/%d] %s - existing user_id=%s", idx, len(resumes), email, user_id)
                else:
                    user = User(
                        email=email,
                        password_hash=hash_password(password),
                        role="candidate",
                        is_active=True,
                    )
                    session.add(user)
                    session.flush()

                    profile = CandidateProfile(
                        user_id=user.id,
                        department=folder.name,
                    )
                    session.add(profile)
                    session.flush()

                    display_name = f"Student {idx} ({first_name_label(folder.name)})"
                    upsert_pii_vault(
                        session,
                        profile.id,
                        name=display_name,
                        email=email,
                    )

                    stored_path = storage.save_resume(profile.id, resume_path.name, file_bytes)
                    doc = Document(
                        candidate_id=profile.id,
                        file_name=resume_path.name,
                        blob_file=stored_path,
                        extracted_text="",
                        sanitized_text="",
                        parsed_data={},
                        github_data={},
                    )
                    session.add(doc)
                    session.flush()
                    profile.default_resume_id = doc.id

                    session.add(
                        AuditLog(
                            actor_id=None,
                            entity_type="user",
                            entity_id=user.id,
                            action="seed_dataset_account",
                            details={"folder": folder.name, "resume": resume_path.name},
                        )
                    )
                    user_id = user.id
                    created_count += 1
                    logger.info("  [%d/%d] %s - created user_id=%s", idx, len(resumes), email, user_id)

            if parse_resumes:
                should_parse, reason = _needs_parse(user_id, reparse_all=reparse_all, reparse_empty=reparse_empty)
                if not should_parse:
                    skipped_already_parsed += 1
                    logger.info("  [%d/%d] %s - skipping parse (%s)", idx, len(resumes), email, reason)
                else:
                    parse_start = time.monotonic()
                    logger.info("  [%d/%d] %s - running upload_and_parse_resume (%s)...", idx, len(resumes), email, reason)
                    try:
                        parse_result = upload_and_parse_resume(user_id, resume_path.name, file_bytes)
                        provider = parse_result.get("parse_provider") if isinstance(parse_result, dict) else None
                        with get_session() as session:
                            profile = session.query(CandidateProfile).filter_by(user_id=user_id).first()
                            if profile:
                                docs = (
                                    session.query(Document)
                                    .filter_by(candidate_id=profile.id)
                                    .order_by(Document.id.desc())
                                    .all()
                                )
                                newest_id = docs[0].id if docs else None
                                _cleanup_duplicate_docs(session, profile, newest_id)
                        parsed_count += 1
                        folder_did_parse = True
                        logger.info(
                            "  [%d/%d] %s - parsed OK in %.2fs (provider=%s, total=%.2fs)",
                            idx,
                            len(resumes),
                            email,
                            time.monotonic() - parse_start,
                            provider,
                            time.monotonic() - item_start,
                        )
                    except Exception as exc:
                        failed_count += 1
                        logger.exception("  [WARN] Failed to parse %s (%s): %s", email, resume_path.name, exc)

                    if item_sleep_seconds > 0 and idx < len(resumes):
                        logger.debug("  Sleeping %.1fs after item...", item_sleep_seconds)
                        time.sleep(item_sleep_seconds)

        logger.info(
            "[Folder %d/%d] '%s' finished in %.2fs (parsed_any=%s)",
            folder_idx,
            len(folders),
            folder.name,
            time.monotonic() - folder_start,
            folder_did_parse,
        )

        if (
            not dry_run
            and parse_resumes
            and folder_did_parse
            and folder_sleep_seconds > 0
            and folder_idx < len(folders)
        ):
            logger.info("Sleeping %.1fs before next folder...", folder_sleep_seconds)
            time.sleep(folder_sleep_seconds)

    logger.info(
        "Done in %.2fs | Created: %d | Parsed: %d | Existing: %d | Already parsed: %d | Failed/Skipped empty: %d",
        time.monotonic() - run_start,
        created_count,
        parsed_count,
        skipped_existing,
        skipped_already_parsed,
        failed_count,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Create dummy candidate accounts from dataset resumes.")
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=PROJECT_ROOT / "dataset resumes" / "Resumes PDF",
        help="Path to the Resumes PDF directory",
    )
    parser.add_argument("--limit", type=int, default=3, help="Top N resumes per folder")
    parser.add_argument("--no-parse", action="store_true", help="Skip intake_graph parsing")
    parser.add_argument(
        "--allow-empty-parse",
        action="store_true",
        help="Create accounts even when OCR/text extraction returns empty",
    )
    parser.add_argument("--reparse-all", action="store_true", help="Re-parse even already-parsed accounts")
    parser.add_argument("--folder-sleep", type=float, default=3.0, help="Seconds to sleep after each folder")
    parser.add_argument("--item-sleep", type=float, default=0.0, help="Seconds to sleep after each resume parse")
    parser.add_argument("--dry-run", action="store_true", help="Preview accounts without writing to DB")
    parser.add_argument("--verbose", action="store_true", help="Enable DEBUG logs")
    parser.add_argument("--log-file", type=Path, default=None, help="Optional path to mirror logs to a file")
    args = parser.parse_args()

    setup_logging(verbose=args.verbose, log_file=args.log_file)

    seed_accounts(
        dataset_root=args.dataset_dir,
        limit_per_folder=args.limit,
        parse_resumes=not args.no_parse,
        allow_empty_parse=args.allow_empty_parse,
        reparse_empty=True,
        reparse_all=args.reparse_all,
        folder_sleep_seconds=args.folder_sleep,
        item_sleep_seconds=args.item_sleep,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
