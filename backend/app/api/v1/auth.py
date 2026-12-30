from datetime import UTC, datetime, timedelta

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import Admin, CurrentUser, Db
from app.core.config import get_settings
from app.core.errors import Conflict, Forbidden, NotFound, TooManyRequests, Unauthorised
from app.core.security import create_access_token, hash_password, verify_password
from app.models import AuditLog, Role, User
from app.models.enums import RoleName
from app.schemas import (
    AccountIn,
    AuditOut,
    LoginIn,
    Page,
    SignUpIn,
    SignUpStatus,
    TokenOut,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.services import audit

router = APIRouter(tags=["Authentication"])
MAX_FAILURES, LOCK_MINUTES = 5, 5
LABELS = {RoleName.ADMIN: "Administrator", RoleName.PLANNER: "Planner", RoleName.VIEWER: "Viewer"}


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Db):
    user = db.scalar(
        select(User).where(User.username == body.username.strip().lower()).with_for_update(of=User)
    )
    now = datetime.now(UTC)
    if user and user.locked_until and user.locked_until > now:
        raise Unauthorised("Too many failed attempts. Try again in a few minutes.")
    if not verify_password(body.password, user.password_hash if user else None) or not user.is_active:
        if user:
            user.failed_logins += 1
            if user.failed_logins >= MAX_FAILURES:
                user.failed_logins, user.locked_until = 0, now + timedelta(minutes=LOCK_MINUTES)
                audit.record(db, user.id, "user.locked", "user", user.id)
            db.commit()
        raise Unauthorised("The username or password is not correct.")
    # Only somebody who knows the password learns which role the account has.
    # An administrator may choose any role, and works with the rights of that role until signing out.
    if body.role and user.role.name not in (body.role, RoleName.ADMIN):
        waiting = body.role == user.requested_role
        reason = "This role has not been approved yet." if waiting else "This account has another role."
        raise Forbidden(f"{reason} Choose {LABELS[user.role.name]} to sign in.")
    user.failed_logins, user.locked_until, user.last_login_at = 0, None, now
    user.acting_role = body.role
    audit.record(db, user.id, "user.login", "user", user.id, role=user.effective_role.value)
    db.commit()
    return {
        "access_token": create_access_token(user.id, user.effective_role.value),
        "user": UserOut.model_validate(user),
    }


@router.get("/auth/signup", response_model=SignUpStatus)
def signup_status():
    """Whether visitors may create their own account on this installation."""
    return {"enabled": get_settings().allow_signup}


@router.post("/auth/signup", response_model=TokenOut, status_code=201)
def signup(body: SignUpIn, db: Db):
    """Create a viewer account and sign in. Only administrators add planners and administrators."""
    settings = get_settings()
    if not settings.allow_signup:
        raise Forbidden("Sign-up is switched off. Ask an administrator for an account.")
    # One limit for everybody keeps a script from filling the database with accounts.
    recent = select(func.count()).where(
        AuditLog.action == "user.signup", AuditLog.created_at > datetime.now(UTC) - timedelta(hours=1)
    )
    if db.scalar(recent) >= settings.signups_per_hour:
        raise TooManyRequests("Too many new accounts were created recently. Try again later.")
    user = _create(db, body, RoleName.VIEWER)
    user.last_login_at = datetime.now(UTC)
    audit.record(db, user.id, "user.signup", "user", user.id)
    db.commit()
    return {"access_token": create_access_token(user.id), "user": UserOut.model_validate(user)}


@router.get("/auth/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(db: Db, _: Admin):
    return db.scalars(select(User).order_by(User.username)).all()


def _role(db, name: RoleName) -> Role:
    return db.scalars(select(Role).where(Role.name == name)).one()


def _create(db, body: AccountIn, role: RoleName) -> User:
    if db.scalar(select(User.id).where(User.username == body.username)):
        raise Conflict("This username is already in use.")
    user = User(username=body.username, full_name=body.full_name, role=_role(db, role),
                password_hash=hash_password(body.password), is_active=True)  # fmt: skip
    db.add(user)
    db.flush()
    return user


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: Db, admin: Admin):
    user = _create(db, body, body.role)
    audit.record(db, admin.id, "user.create", "user", user.id, username=user.username, role=body.role.value)
    db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, db: Db, admin: Admin):
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("User not found.")
    changes = body.model_dump(exclude_none=True)
    if user.id == admin.id and (
        changes.get("is_active") is False or changes.get("role", RoleName.ADMIN) != RoleName.ADMIN
    ):
        raise Conflict("You cannot remove your own administrator access.")
    if "password" in changes:
        user.password_hash = hash_password(changes.pop("password"))
        audit.record(db, admin.id, "user.password_reset", "user", user.id)
    if "role" in changes:
        user.role, user.requested_role = _role(db, changes["role"]), None
        changes["role"] = changes["role"].value
    for name in ("full_name", "is_active"):
        if name in changes:
            setattr(user, name, changes[name])
    if changes:
        audit.record(db, admin.id, "user.update", "user", user.id, **changes)
    db.commit()
    return user


@router.get("/audit-logs", response_model=Page[AuditOut])
def audit_logs(db: Db, _: Admin, limit: int = 50, offset: int = 0):
    limit, offset = max(1, min(limit, 200)), max(0, offset)
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit).offset(offset))
    items = [
        AuditOut(
            username=r.user.username if r.user else None,
            **{f: getattr(r, f) for f in AuditOut.model_fields if f != "username"},
        )
        for r in rows
    ]
    return {"items": items, "total": db.scalar(select(func.count()).select_from(AuditLog))}
