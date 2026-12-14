"""add user_type discriminator and AdminUser superuser flag

Revision ID: c4d8e2f6a1b3
Revises: b7c1a9e4d2f0
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4d8e2f6a1b3'
down_revision: Union[str, Sequence[str], None] = 'b7c1a9e4d2f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "user_type",
            sa.String(length=16),
            nullable=False,
            server_default="user",
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "is_superuser",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_index("ix_users_user_type", "users", ["user_type"])
    dialect = op.get_bind().dialect.name
    superuser_value = "1" if dialect == "sqlite" else "true"
    op.execute(
        "UPDATE users SET user_type = 'admin', "
        f"is_superuser = {superuser_value} WHERE is_admin"
    )


def downgrade() -> None:
    op.drop_index("ix_users_user_type", table_name="users")
    op.drop_column("users", "is_superuser")
    op.drop_column("users", "user_type")
