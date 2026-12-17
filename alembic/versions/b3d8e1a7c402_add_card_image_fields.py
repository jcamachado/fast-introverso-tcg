"""add card front, back, and gallery image fields

Revision ID: b3d8e1a7c402
Revises: a71f5c2d9e03
Create Date: 2026-12-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b3d8e1a7c402"
down_revision: Union[str, Sequence[str], None] = "a71f5c2d9e03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("cards") as batch_op:
        batch_op.alter_column(
            "picture_path",
            new_column_name="front_img",
            existing_type=sa.String(length=255),
            existing_nullable=True,
        )
        batch_op.add_column(sa.Column("back_img", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("gallery", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("cards") as batch_op:
        batch_op.drop_column("gallery")
        batch_op.drop_column("back_img")
        batch_op.alter_column(
            "front_img",
            new_column_name="picture_path",
            existing_type=sa.String(length=255),
            existing_nullable=True,
        )
