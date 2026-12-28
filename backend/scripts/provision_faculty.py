import argparse
from getpass import getpass

from middleware.error_handler import AppError
from providers.db_provider import init_db
from services.auth_service import provision_faculty_account


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision a trusted faculty account.")
    parser.add_argument("--email", required=True, help="Faculty email address")
    parser.add_argument("--name", required=True, help="Faculty full name")
    parser.add_argument("--employee-id", help="Institutional employee ID")
    parser.add_argument("--college", help="Institution name")
    parser.add_argument("--department", help="Department")
    parser.add_argument("--designation", help="Faculty designation")
    args = parser.parse_args()

    password = getpass("New faculty password (minimum 12 characters): ")
    confirmation = getpass("Confirm faculty password: ")
    if password != confirmation:
        parser.error("Passwords do not match")

    init_db()
    try:
        faculty = provision_faculty_account(
            args.email,
            password,
            name=args.name,
            employee_id=args.employee_id,
            college=args.college,
            department=args.department,
            designation=args.designation,
        )
    except AppError as error:
        parser.error(error.message)

    print(f"Faculty account provisioned for {faculty['email']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
