from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

DEFAULT_DATASET_DIR = Path(__file__).resolve().parent / "dataset resumes" / "Resumes PDF"
DEFAULT_ARCHIVE_DIR = Path(__file__).resolve().parent / "dataset resumes" / "_removed_folders_backup"

# Maps normalized folder keys -> canonical B.Tech placement group name.
# Any folder normalizing to the same group after the first kept one is treated as a duplicate.
BTECH_ALLOWED_GROUPS: dict[str, str] = {
    # Software, Web & App Development
    "pythondeveloper": "Python Developer",
    "javadeveloper": "Java Developer",
    "dotnetdeveloper": "DotNet Developer",
    "dot": "DotNet Developer",
    "reactdeveloper": "React Developer",
    "react": "React Developer",
    "webdesigning": "Web Designing",
    "designing": "Web Designing",
    # Data, AI & Databases
    "datascience": "Data Science",
    "database": "Database",
    "sqldeveloper": "SQL Developer",
    "sql": "SQL Developer",
    "etldeveloper": "ETL Developer",
    "etl": "ETL Developer",
    "blockchain": "Blockchain",
    # Cloud, DevOps, Security & IT
    "devopsengineer": "DevOps Engineer",
    "networksecurityengineer": "Network Security Engineer",
    "nse": "Network Security Engineer",
    "informationtechnology": "Information Technology",
    "it": "Information Technology",
    "sapdeveloper": "SAP Developer",
    "sap": "SAP Developer",
    # QA & Analytics
    "testing": "Testing",
    "businessanalyst": "Business Analyst",
    # Core Engineering (Mechanical, Electrical, Civil)
    "mechanicalengineer": "Mechanical Engineer",
    "electricalengineering": "Electrical Engineering",
    "electricalengineer": "Electrical Engineering",
    "civilengineer": "Civil Engineer",
    # Optional placement/management tracks commonly seen in campus drives
    "operationsmanager": "Operations Manager",
    "operationmanager": "Operations Manager",
    "pmo": "PMO",
    "management": "Management",
    "managment": "Management",
}


def normalize_key(folder_name: str) -> str:
    """Normalize folder name to catch duplicates like 'Data Science', 'data science resumes', 'DataScience'."""
    s = folder_name.strip().lower()
    s = re.sub(r"\bresumes?\b", "", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


def count_pdfs(folder: Path) -> int:
    return sum(1 for f in folder.iterdir() if f.is_file() and f.suffix.lower() == ".pdf")


def clean_dataset_folders(
    dataset_dir: Path,
    *,
    dry_run: bool = True,
    archive_dir: Path | None = None,
) -> dict[str, list[str]]:
    if not dataset_dir.exists() or not dataset_dir.is_dir():
        raise FileNotFoundError(f"Dataset directory not found: {dataset_dir}")

    # Sort so deterministic folders are chosen when duplicates exist;
    # prefer folders with PDFs and shorter/cleaner names.
    subfolders = sorted(
        [p for p in dataset_dir.iterdir() if p.is_dir() and not p.name.startswith("_")],
        key=lambda p: (-count_pdfs(p), len(p.name), p.name.lower()),
    )

    seen_groups: set[str] = set()
    kept: list[str] = []
    removed_unrelated: list[str] = []
    removed_duplicates: list[str] = []

    if not dry_run and archive_dir is not None:
        archive_dir.mkdir(parents=True, exist_ok=True)

    for folder in subfolders:
        key = normalize_key(folder.name)
        group = BTECH_ALLOWED_GROUPS.get(key)

        if group is None:
            removed_unrelated.append(folder.name)
            reason = "non-B.Tech / off-topic"
        elif group in seen_groups:
            removed_duplicates.append(folder.name)
            reason = f"duplicate of '{group}'"
        else:
            seen_groups.add(group)
            kept.append(folder.name)
            continue

        if dry_run:
            print(f"[DRY-RUN REMOVE] '{folder.name}' ({count_pdfs(folder)} PDFs) -> {reason}")
        elif archive_dir is not None:
            dest = archive_dir / folder.name
            if dest.exists():
                shutil.rmtree(dest)
            shutil.move(str(folder), str(dest))
            print(f"[ARCHIVED] '{folder.name}' -> {dest} ({reason})")
        else:
            shutil.rmtree(folder)
            print(f"[DELETED] '{folder.name}' ({reason})")

    print("\n--- Summary ---")
    print(f"Kept ({len(kept)}): {kept}")
    print(f"Removed unrelated ({len(removed_unrelated)}): {removed_unrelated}")
    print(f"Removed duplicates ({len(removed_duplicates)}): {removed_duplicates}")

    return {
        "kept": kept,
        "removed_unrelated": removed_unrelated,
        "removed_duplicates": removed_duplicates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Filter 'Resumes PDF' to keep clean, non-duplicate B.Tech placement folders."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to 'Resumes PDF' folder",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually modify folders (default is dry-run preview)",
    )
    parser.add_argument(
        "--delete-permanently",
        action="store_true",
        help="Permanently delete removed folders instead of moving them to archive-dir",
    )
    parser.add_argument(
        "--archive-dir",
        type=Path,
        default=DEFAULT_ARCHIVE_DIR,
        help="Backup directory when moving folders out instead of permanent delete",
    )
    args = parser.parse_args()

    archive_target = None if args.delete_permanently else args.archive_dir
    clean_dataset_folders(
        args.dataset_dir,
        dry_run=not args.apply,
        archive_dir=archive_target,
    )


if __name__ == "__main__":
    main()