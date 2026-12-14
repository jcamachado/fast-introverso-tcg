"""rename cards.variant to holo_pattern

Revision ID: b7c1a9e4d2f0
Revises: a59c0761c026
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7c1a9e4d2f0'
down_revision: Union[str, Sequence[str], None] = 'a59c0761c026'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _rename_column(old_name: str, new_name: str) -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("cards")}
    if old_name not in columns:
        return
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("cards") as batch_op:
            batch_op.alter_column(old_name, new_column_name=new_name)
    else:
        op.alter_column("cards", old_name, new_column_name=new_name)


def upgrade() -> None:
    _rename_column("variant", "holo_pattern")


def downgrade() -> None:
    _rename_column("holo_pattern", "variant")
