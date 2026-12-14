"""add many-to-many card group memberships

Revision ID: f6a2c9d1e4b7
Revises: d9e3f7a51c20
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f6a2c9d1e4b7"
down_revision: Union[str, Sequence[str], None] = "d9e3f7a51c20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "card_group_memberships",
        sa.Column(
            "card_id",
            sa.Integer(),
            sa.ForeignKey("cards.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "group_id",
            sa.Integer(),
            sa.ForeignKey("card_groups.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index(
        "ix_card_group_memberships_group_id",
        "card_group_memberships",
        ["group_id"],
    )
    op.execute(
        sa.text(
            "INSERT INTO card_group_memberships (card_id, group_id) "
            "SELECT id, group_id FROM cards WHERE group_id IS NOT NULL"
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("cards")}
    if "group_id" not in columns:
        with op.batch_alter_table("cards") as batch_op:
            batch_op.add_column(sa.Column("group_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                "fk_cards_group_id_card_groups",
                "card_groups",
                ["group_id"],
                ["id"],
                ondelete="SET NULL",
            )
    op.execute(
        sa.text(
            "UPDATE cards SET group_id = ("
            "SELECT MIN(group_id) FROM card_group_memberships "
            "WHERE card_group_memberships.card_id = cards.id"
            ")"
        )
    )
    op.drop_index(
        "ix_card_group_memberships_group_id",
        table_name="card_group_memberships",
    )
    op.drop_table("card_group_memberships")
