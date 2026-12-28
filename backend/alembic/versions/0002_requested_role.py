"""role requested at sign-up

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

NAMES = ("admin", "planner", "viewer")


def upgrade() -> None:
    kind = sa.Enum(*NAMES, name="requested_role_name", native_enum=False, create_constraint=True, length=32)
    op.add_column("users", sa.Column("requested_role", kind, nullable=True))


def downgrade() -> None:
    op.drop_column("users", "requested_role")
