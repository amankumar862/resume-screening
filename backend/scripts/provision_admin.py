import argparse
from getpass import getpass

from middleware.error_handler import AppError
from providers.db_provider import init_db
from services.auth_service import provision_admin_account


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision a trusted administrator account.")
    parser.add_argument("--email", required=True, help="Administrator email address")
    args = parser.parse_args()

    password = getpass("New administrator password (minimum 12 characters): ")
    confirmation = getpass("Confirm administrator password: ")
    if password != confirmation:
        parser.error("Passwords do not match")

    init_db()
    try:
        admin = provision_admin_account(args.email, password)
    except AppError as error:
        parser.error(error.message)

    print(f"Administrator account provisioned for {admin['email']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
