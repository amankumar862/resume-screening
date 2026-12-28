"""Add or remove the sample students and companies in the main app's own database.

Only student and company accounts are added. The sample password is published in this
repository, so it must never belong to an admin or faculty account here.
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from config import Config  # noqa: E402
from models import User  # noqa: E402
from providers.db_provider import get_session, init_db  # noqa: E402
from scripts.demo_data import remove_people, sample_emails, seed_people  # noqa: E402


def back_up() -> None:
    prefix = "sqlite:///"
    if not Config.DATABASE_URL.startswith(prefix):
        return
    source = Path(Config.DATABASE_URL.removeprefix(prefix))
    if not source.exists():
        return
    folder = BACKEND / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"before_samples_{datetime.now():%Y%m%d_%H%M%S}.db"
    original, copy = sqlite3.connect(source), sqlite3.connect(target)
    try:
        original.backup(copy)
    finally:
        original.close()
        copy.close()
    print(f"Backup saved: backend/backups/{target.name}")


def main() -> None:
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action not in {"add", "remove"} or Config.DEMO_MODE:
        raise SystemExit("Usage: python scripts/samples.py add|remove")
    back_up()
    init_db()
    if action == "remove":
        print(f"Removed {remove_people()} sample accounts and everything linked to them.")
        return
    with get_session() as session:
        if session.query(User).filter(User.email.in_(sample_emails())).first():
            raise SystemExit("Sample data is already in the app. Run remove-samples.bat first to start over.")
        admin = session.query(User).filter_by(role="admin").order_by(User.id).first()
        admin_id = admin.id if admin else None
    print("Adding sample companies and students. The first run may download the scoring model...")
    try:
        seed_people(admin_id)
    except BaseException:
        remove_people()
        print("Something went wrong, so the partly added sample data was removed.")
        raise
    print("Done. Refresh the app to see the sample data.")


if __name__ == "__main__":
    main()
