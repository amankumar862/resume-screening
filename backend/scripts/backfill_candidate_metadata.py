import argparse
import math
import random
import re
import sys
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from models import AuditLog, CandidateProfile  # noqa: E402
from providers.db_provider import get_session, init_db  # noqa: E402

DEPT_TO_BRANCH = {
    "blockchain": "cs",
    "businessanalyst": "ba",
    "civilengineer": "cv",
    "data science": "ds",
    "database": "cs",
    "devops engineer": "cs",
    "dot": "cs",
    "electricalengineer": "ee",
    "etl developer": "cs",
    "information technology": "is",
    "javadeveloper": "cs",
    "management": "ba",
    "mechanical engineer resumes": "me",
    "nse": "ec",
    "operations manager resumes": "me",
    "pmo resumes": "cs",
    "python developer": "cs",
    "react developer": "cs",
    "sap developer": "is",
    "sql developer resumes": "cs",
    "testing": "cs",
    "web designing resumes": "cs",
}


def infer_branch_code(department: str | None) -> str:
    if not department:
        return "cs"
    key = " ".join(department.strip().lower().split())
    if key in DEPT_TO_BRANCH:
        return DEPT_TO_BRANCH[key]
    first = re.sub(r"[^a-z]", "", key.split()[0]) if key else "cs"
    return first[:2] or "cs"


def compute_semester_from_passout_year(
    passout_year: int,
    *,
    program_years: int = 4,
    ref_date: date | None = None,
) -> int:
    """Estimate current semester (1..2*program_years) from graduation year."""
    today = ref_date or date.today()
    total_sems = program_years * 2
    # Assume graduation completes around June (month 6) of passout_year.
    months_remaining = (passout_year - today.year) * 12 + (6 - today.month)
    remaining_sems = max(1, min(total_sems, math.ceil(months_remaining / 6)))
    sem = total_sems - remaining_sems + 1
    return max(1, min(total_sems, sem))


def backfill_candidates(
    *,
    enroll_year_yy: str = "24",
    passout_years: list[int] | None = None,
    program_years: int = 4,
    college: str = "SVIT / Sai Vidya Institute of Technology",
    cgpa_min: float = 5.0,
    cgpa_max: float = 10.0,
    seed: int = 42,
    overwrite_existing: bool = False,
    dry_run: bool = False,
) -> None:
    rng = random.Random(seed)
    year_pool = passout_years or [2026, 2027, 2028, 2029]
    init_db()

    updated = 0
    skipped = 0

    with get_session() as session:
        profiles = session.query(CandidateProfile).order_by(CandidateProfile.id.asc()).all()
        used_usns = {p.usn for p in profiles if p.usn}
        roll_counters: dict[str, int] = {}

        for profile in profiles:
            branch = infer_branch_code(profile.department)
            prefix = f"1va{enroll_year_yy.lower()}{branch}"
            changes: list[str] = []

            if overwrite_existing or not profile.usn:
                roll = roll_counters.get(prefix, 0) + 1
                while True:
                    candidate_usn = f"{prefix}{roll:03d}"
                    roll += 1
                    if candidate_usn not in used_usns or candidate_usn == profile.usn:
                        break
                roll_counters[prefix] = roll - 1
                used_usns.add(candidate_usn)
                profile.usn = candidate_usn
                changes.append(f"usn={candidate_usn}")

            if overwrite_existing or profile.cgpa is None:
                cgpa = round(rng.uniform(cgpa_min, cgpa_max), 2)
                profile.cgpa = cgpa
                changes.append(f"cgpa={cgpa}")

            passout_set_now = False
            if overwrite_existing or profile.passout_year is None:
                chosen_year = rng.choice(year_pool)
                profile.passout_year = chosen_year
                passout_set_now = True
                changes.append(f"passout_year={chosen_year}")

            # Assign semester to anyone whose passout_year was just set (or is missing/overwritten).
            if (passout_set_now or overwrite_existing or profile.semester is None) and profile.passout_year is not None:
                sem = compute_semester_from_passout_year(
                    profile.passout_year,
                    program_years=program_years,
                )
                profile.semester = sem
                changes.append(f"semester={sem}")

            if overwrite_existing or profile.experience_years is None:
                exp = round(rng.choice([0.0, 0.0, 0.5, 1.0, 1.5, 2.0, 3.0]), 1)
                profile.experience_years = exp
                changes.append(f"experience_years={exp}")

            if overwrite_existing or not profile.college:
                profile.college = college
                changes.append(f"college={college}")

            if changes:
                updated += 1
                if dry_run:
                    print(f"[DRY-RUN] candidate_id={profile.id} -> {', '.join(changes)}")
                else:
                    session.add(
                        AuditLog(
                            actor_id=None,
                            entity_type="candidate",
                            entity_id=profile.id,
                            action="backfill_candidate_metadata",
                            details={"changes": changes},
                        )
                    )
            else:
                skipped += 1

    print(f"Done. Updated: {updated}, Skipped (already complete): {skipped}, Dry-run: {dry_run}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill USN, CGPA, passout_year, semester, and experience.")
    parser.add_argument("--enroll-yy", default="24", help="2-digit enrollment year for USN (e.g. 24 -> 1va24cs001)")
    parser.add_argument(
        "--passout-years",
        type=int,
        nargs="+",
        default=[2026, 2027, 2028, 2029],
        help="Pool of graduation years to sample randomly",
    )
    parser.add_argument("--program-years", type=int, default=4, help="Degree duration in years (default: 4)")
    parser.add_argument("--college", default="SVIT / Sai Vidya Institute of Technology", help="College name to set if blank")
    parser.add_argument("--cgpa-min", type=float, default=5.0)
    parser.add_argument("--cgpa-max", type=float, default=10.0)
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing fields")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    backfill_candidates(
        enroll_year_yy=args.enroll_yy,
        passout_years=args.passout_years,
        program_years=args.program_years,
        college=args.college,
        cgpa_min=args.cgpa_min,
        cgpa_max=args.cgpa_max,
        seed=args.seed,
        overwrite_existing=args.overwrite,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
