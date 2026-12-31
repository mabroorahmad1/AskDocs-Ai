import argparse
import asyncio
import os
import sys

from app.core.database import close_mongo_connection, get_database
from app.core.security import hash_password
from app.features.users.repository import UsersRepository


async def _run_create_admin(email: str, password: str, display_name: str) -> None:
    db = get_database()
    repo = UsersRepository(db)

    clean_email = email.strip().lower()
    existing = await repo.get_by_email(clean_email)
    if existing:
        print(f"[ERROR] User with email '{clean_email}' already exists.")
        await close_mongo_connection()
        sys.exit(1)

    hashed = hash_password(password)
    user = await repo.create_user(
        email=clean_email,
        password_hash=hashed,
        display_name=display_name.strip() or "Admin",
        role="admin",
    )
    print(f"[SUCCESS] Admin account created successfully! User ID: {user['_id']}")
    await close_mongo_connection()


def main() -> None:
    parser = argparse.ArgumentParser(description="AskDocs Administrative CLI")
    subparsers = parser.add_subparsers(dest="command")

    admin_parser = subparsers.add_parser("create-admin", help="Create an admin user account")
    admin_parser.add_argument(
        "--email", default=os.getenv("ADMIN_EMAIL"), help="Admin email address"
    )
    admin_parser.add_argument(
        "--password", default=os.getenv("ADMIN_PASSWORD"), help="Admin password"
    )
    admin_parser.add_argument(
        "--name", default=os.getenv("ADMIN_NAME", "Administrator"), help="Admin display name"
    )

    args = parser.parse_args()

    if args.command == "create-admin":
        email = args.email
        password = args.password
        name = args.name

        if not email:
            email = input("Admin Email: ").strip()
        if not password:
            import getpass

            password = getpass.getpass("Admin Password (min 8 chars): ").strip()

        if len(password) < 8:
            print("[ERROR] Password must be at least 8 characters long.")
            sys.exit(1)

        asyncio.run(_run_create_admin(email, password, name))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
