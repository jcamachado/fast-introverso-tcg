"""add user follow relationships

Revision ID: a71f5c2d9e03
Revises: f6a2c9d1e4b7
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a71f5c2d9e03"
down_revision: Union[str, Sequence[str], None] = "f6a2c9d1e4b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_follows",
        sa.Column(
            "follower_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "followed_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.CheckConstraint(
            "follower_id <> followed_id",
            name="ck_user_follows_not_self",
        ),
    )
    op.create_index(
        "ix_user_follows_followed_id",
        "user_follows",
        ["followed_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_follows_followed_id", table_name="user_follows")
    op.drop_table("user_follows")
