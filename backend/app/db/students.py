"""Lists students, fixes their names and deletes wrong or duplicate student accounts (terminal only, not on the website).

Run from the backend/ folder, with DATABASE_URL pointing at the database:
    python -m app.db.students --list
    python -m app.db.students --delete name@kbtu.kz [--delete other@kbtu.kz ...] [--yes]
    python -m app.db.students --rename name@kbtu.kz "Aliya Serikova"

Deleting removes the account and everything it owns (answers, sign-ins, feedback, requests).
A proposed group with that student is removed too. Students in an approved group are refused.
"""

import argparse
import sys

from fastapi import HTTPException
from sqlalchemy import select

from pydantic import ValidationError

import app.models  # noqa: F401
from app.db.session import SessionLocal
from app.models.user import User, UserRole
from app.schemas.auth import RegisterRequest
from app.services import manager as manager_service


def list_students() -> None:
    with SessionLocal() as db:
        rows = manager_service.list_students(db)
    print(f"{len(rows)} students")
    for row in rows:
        print(f"{row.id:>5}  {row.email:<35} {row.full_name:<30} {row.status}")


def delete(emails: list[str], yes: bool) -> int:
    failed = 0
    for raw in emails:
        email = raw.strip().lower()
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email, User.role == UserRole.STUDENT))
            if user is None:
                print(f"Not found: no student with email {email}.", file=sys.stderr)
                failed += 1
                continue
            label = f"{user.full_name} <{user.email}> (id {user.id})"
            if not yes and input(f"Delete {label} for good? Type yes: ").strip().lower() != "yes":
                print("Skipped.")
                continue
            try:
                manager_service.delete_student(db, user.id)
            except HTTPException as error:
                print(f"Not deleted: {error.detail}", file=sys.stderr)
                failed += 1
                continue
        print(f"Deleted {label}.")
    return 1 if failed else 0


def rename(email: str, full_name: str) -> int:
    """Fixes a student's name, e.g. a missing last name from before both names were required."""
    try:
        # Same name rules as registration (the email and password here are only placeholders).
        name = RegisterRequest(full_name=full_name, email="x@kbtu.kz", password="placeholder1").full_name
    except ValidationError:
        print("Not saved: enter the full name, e.g. \"Aliya Serikova\".", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.strip().lower(), User.role == UserRole.STUDENT))
        if user is None:
            print(f"Not found: no student with email {email}.", file=sys.stderr)
            return 1
        old = user.full_name
        user.full_name = name
        db.commit()
    print(f"Renamed {email}: {old} -> {name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="List students, fix a name, or delete wrong student accounts.")
    parser.add_argument("--list", action="store_true", help="Show all students.")
    parser.add_argument("--delete", action="append", default=[], metavar="EMAIL", help="Student email to delete.")
    parser.add_argument("--yes", action="store_true", help="Do not ask to confirm each deletion.")
    parser.add_argument("--rename", nargs=2, metavar=("EMAIL", "FULL_NAME"), help='e.g. --rename a@kbtu.kz "Aliya Serikova"')
    args = parser.parse_args()
    if args.rename:
        return rename(*args.rename)
    if not args.list and not args.delete:
        parser.print_help()
        return 1
    if args.list:
        list_students()
    return delete(args.delete, args.yes) if args.delete else 0


if __name__ == "__main__":
    raise SystemExit(main())
