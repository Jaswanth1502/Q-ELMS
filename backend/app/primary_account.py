"""Make one account the primary one: an administrator, who can also sign in as planner or viewer.

Usage: python -m app.primary_account NAME [--new-password | --choose-password]

NAME is a username or an email address. An existing account keeps its password unless one of the
options is given. An account that does not exist is created. All other data is left alone.
"""

import argparse
import getpass
import secrets
import sys

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import new_session
from app.core.security import hash_password
from app.models import Role, User
from app.models.enums import RoleName
from app.schemas import AccountIn
from app.services import audit


def make_primary(db: Session, name: str, password: str | None = None) -> tuple[User, str | None]:
    """Returns the account, and its password when one was generated here."""
    name = name.strip().lower()
    admin = db.scalars(select(Role).where(Role.name == RoleName.ADMIN)).one()
    user, generated = db.scalar(select(User).where(User.username == name)), None
    if user is None and not password:
        password = generated = secrets.token_urlsafe(12)
    if password:
        AccountIn(username=name, full_name=name, password=password)
    if user is None:
        user = User(username=name, full_name="Primary Administrator", role=admin)
        db.add(user)
    if password:
        user.password_hash = hash_password(password)
    user.role, user.requested_role, user.is_active = admin, None, True
    user.failed_logins, user.locked_until = 0, None
    db.flush()
    audit.record(db, user.id, "user.make_primary", "user", user.id, password_changed=bool(password))
    return user, generated


def main() -> None:
    parser = argparse.ArgumentParser(description="Make one account the primary administrator.")
    parser.add_argument("name", help="username or email address")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--new-password", action="store_true", help="replace the password by a generated one")
    group.add_argument("--choose-password", action="store_true", help="type a new password")
    options = parser.parse_args()
    password = None
    if options.choose_password:
        password = getpass.getpass("New password (10 or more characters): ")
        if password != getpass.getpass("Repeat it: "):
            sys.exit("The passwords are not the same. Nothing was changed.")
        if len(password) < 10:
            sys.exit("The password needs 10 or more characters. Nothing was changed.")
    elif options.new_password:
        password = secrets.token_urlsafe(12)
    with new_session() as db:
        try:
            user, generated = make_primary(db, options.name, password)
        except ValidationError:
            sys.exit("Use an email address, or 3 to 60 letters, digits, dots or dashes. Nothing was changed.")
        db.commit()
        print(f"'{user.username}' is now the primary account.")
        print("It can sign in as administrator, planner or viewer.")
        if generated or options.new_password:
            print(f"Its password: {generated or password}  (shown once)")
        elif not password:
            print("Its password was not changed.")


if __name__ == "__main__":
    main()
