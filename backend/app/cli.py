"""Maintenance commands.  Usage: python -m app.cli create-admin --email … --name …"""

import argparse
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import create_invitation_token
from app.db import SessionLocal
from app.models import Role, User


def create_admin(email: str, name: str) -> str:
    """Create the administrator (or reuse a pending one) and return its activation link."""
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is not None and user.password_hash is not None:
            raise SystemExit("That user already has a password; use the reset flow instead.")
        if user is None:
            user = User(email=email.lower(), full_name=name, role=Role.ADMIN)
            db.add(user)
            db.commit()
        elif user.role != Role.ADMIN:
            raise SystemExit("That e-mail belongs to a non-admin user.")
        token = create_invitation_token(user.id, user.email)
    return f"{get_settings().frontend_url}/activate?token={token}"


def invitation_link(email: str) -> str:
    """Activation link for a user who has not set a password yet (when e-mail is unavailable)."""
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            raise SystemExit("No user with that e-mail.")
        if user.password_hash is not None:
            raise SystemExit("That user already has a password; use the reset flow instead.")
        token = create_invitation_token(user.id, user.email)
    return f"{get_settings().frontend_url}/activate?token={token}"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    admin = sub.add_parser("create-admin", help="create the first administrator")
    admin.add_argument("--email", required=True)
    admin.add_argument("--name", required=True)
    link = sub.add_parser("invitation-link", help="print the activation link of a pending user")
    link.add_argument("--email", required=True)
    opened = sub.add_parser("open-backup", help="decrypt a backup file (.mrb) into a JSON file")
    opened.add_argument("source")
    opened.add_argument("target")
    sub.add_parser(
        "two-factor-off",
        help="stop asking for the e-mailed code (if the mail server breaks and nobody can sign in)",
    )
    restored = sub.add_parser(
        "restore-backup", help="load a backup (.mrb) into the EMPTY database of DATABASE_URL"
    )
    restored.add_argument("source")
    args = parser.parse_args(argv)
    if args.command == "create-admin":
        print(create_admin(args.email, args.name))
    elif args.command == "invitation-link":
        print(invitation_link(args.email))
    elif args.command == "open-backup":
        import json

        from app.services.backup import open_sealed

        with open(args.source, "rb") as source:
            payload = open_sealed(source.read())
        with open(args.target, "w", encoding="utf-8") as target:
            json.dump(payload, target, ensure_ascii=False, indent=1)
        print(f"{sum(len(r) for r in payload['tables'].values())} rows written to {args.target}")
    elif args.command == "two-factor-off":
        from app.services.app_settings import set_two_factor_roles

        with SessionLocal() as db:
            set_two_factor_roles(db, set())
        print(
            "Nobody is asked for the e-mailed code now (also unset EMAIL_LOGIN_CODE if you set it)."
        )
    elif args.command == "restore-backup":
        from app.services.backup import open_sealed, restore

        with open(args.source, "rb") as source:
            payload = open_sealed(source.read())
        with SessionLocal() as db:
            try:
                print(f"{restore(db, payload)} rows restored")
            except ValueError as error:
                raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main(sys.argv[1:])
