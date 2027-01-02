"""Add a person to a workspace as its administrator, outside the application.

With DP_SEPARATE_ADMIN=true a buyer cannot create the people who approve or audit their purchases.
Run from apps/api:  python -m app.admin <buyer username> <new username> "<display name>" approver
Settings are read from the project's .env, as the application reads them.
"""
from __future__ import annotations

import getpass
import secrets
import sys
from pathlib import Path

if __name__ == "__main__":  # before .db reads DATABASE_URL
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[3] / ".env")

from . import audit
from .db import LocalProfile, SessionLocal, User, init_db


def add_member(owner_username: str, username: str, name: str, role: str, password: str) -> None:
    from .api import _password_digest

    if role not in ("approver", "auditor"):
        raise ValueError("Role must be approver or auditor")
    if len(password) < 12:
        raise ValueError("The password needs at least 12 characters")
    with SessionLocal() as db:
        owner = db.get(LocalProfile, owner_username.lower())
        if not owner:
            raise ValueError("No such buyer account")
        if db.get(LocalProfile, username.lower()):
            raise ValueError("Choose another username")
        member = User(name=name.strip(), title=role.capitalize(), role=role, workspace_id=db.get(User, owner.user_id).workspace_id)
        db.add(member)
        db.flush()
        salt = secrets.token_hex(16)
        db.add(LocalProfile(username=username.lower(), user_id=member.id, salt=salt, verifier=_password_digest(password, salt)))
        audit.record(db, None, "administrator", "member_added", {"username": username.lower(), "role": role})
        db.commit()


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    init_db()
    add_member(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], getpass.getpass("Password for the new person: "))
    print("Added.")
