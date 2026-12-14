"""convert user ids from integers to UUID strings

Revision ID: d9e3f7a51c20
Revises: c4d8e2f6a1b3
Create Date: 2026-12-14

Existing user ids are replaced with fresh UUIDs and every referencing
owner_id (cards, card_groups) is updated to match. Data is preserved.
Downgrading assigns sequential integer ids instead.
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd9e3f7a51c20'
down_revision: Union[str, Sequence[str], None] = 'c4d8e2f6a1b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _alter_id_columns(new_type, using: str | None = None):
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column("id", type_=new_type)
        with op.batch_alter_table("cards") as batch_op:
            batch_op.alter_column("owner_id", type_=new_type)
        with op.batch_alter_table("card_groups") as batch_op:
            batch_op.alter_column("owner_id", type_=new_type)
    else:
        kwargs = {"postgresql_using": using} if using else {}
        op.alter_column("users", "id", type_=new_type, **kwargs)
        op.alter_column("cards", "owner_id", type_=new_type, **kwargs)
        op.alter_column("card_groups", "owner_id", type_=new_type, **kwargs)


def _remap_user_ids(id_factory):
    bind = op.get_bind()
    user_ids = [
        str(row[0])
        for row in bind.execute(sa.text("SELECT id FROM users ORDER BY id"))
    ]
    mapping = {old_id: str(id_factory(index)) for index, old_id in enumerate(user_ids, start=1)}
    for old_id, new_id in mapping.items():
        bind.execute(
            sa.text("UPDATE users SET id = :new WHERE id = :old"),
            {"new": new_id, "old": old_id},
        )
        bind.execute(
            sa.text("UPDATE cards SET owner_id = :new WHERE owner_id = :old"),
            {"new": new_id, "old": old_id},
        )
        bind.execute(
            sa.text("UPDATE card_groups SET owner_id = :new WHERE owner_id = :old"),
            {"new": new_id, "old": old_id},
        )


def upgrade() -> None:
    _alter_id_columns(sa.String(length=36), using="id::varchar(36)")
    _remap_user_ids(lambda _index: uuid.uuid4())


def downgrade() -> None:
    _remap_user_ids(lambda index: index)
    _alter_id_columns(sa.Integer(), using="NULLIF(id, '')::integer")
