from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session, user_id: int | None, action: str, entity_type: str, entity_id: int | None = None, **details
) -> None:
    """Add an audit entry to the current transaction, so it commits or rolls back with the change."""
    db.add(
        AuditLog(
            user_id=user_id, action=action, entity_type=entity_type, entity_id=entity_id, details=details
        )
    )
