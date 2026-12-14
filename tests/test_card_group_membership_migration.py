import importlib.util
import unittest
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.models import Card, CardGroup, card_group_association


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "f6a2c9d1e4b7_add_card_group_memberships.py"
)
SPEC = importlib.util.spec_from_file_location(
    "card_group_membership_migration",
    MIGRATION_PATH,
)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


class CardGroupMembershipMigrationTests(unittest.TestCase):
    def test_model_exposes_many_to_many_card_group_memberships(self):
        self.assertIn("card_group_memberships", Card.metadata.tables)
        self.assertIn("groups", Card.__mapper__.relationships)
        self.assertIn("member_cards", CardGroup.__mapper__.relationships)
        self.assertEqual(
            set(card_group_association.primary_key.columns.keys()),
            {"card_id", "group_id"},
        )

    def test_migration_preserves_existing_assignment_and_downgrade(self):
        engine = sa.create_engine("sqlite:///:memory:")
        metadata = sa.MetaData()
        groups = sa.Table(
            "card_groups",
            metadata,
            sa.Column("id", sa.Integer, primary_key=True),
        )
        cards = sa.Table(
            "cards",
            metadata,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column(
                "group_id",
                sa.Integer,
                sa.ForeignKey("card_groups.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        metadata.create_all(engine)

        with engine.begin() as connection:
            connection.execute(groups.insert(), [{"id": 2}, {"id": 5}])
            connection.execute(cards.insert(), [{"id": 1, "group_id": 5}])
            original_op = MIGRATION.op
            MIGRATION.op = Operations(MigrationContext.configure(connection))
            try:
                MIGRATION.upgrade()
                memberships = connection.execute(
                    sa.text(
                        "SELECT card_id, group_id FROM card_group_memberships "
                        "ORDER BY card_id, group_id"
                    )
                ).all()
                self.assertEqual(memberships, [(1, 5)])

                connection.execute(
                    sa.text(
                        "INSERT INTO card_group_memberships (card_id, group_id) "
                        "VALUES (1, 2)"
                    )
                )
                MIGRATION.downgrade()
                self.assertEqual(
                    connection.execute(
                        sa.select(cards.c.group_id).where(cards.c.id == 1)
                    ).scalar_one(),
                    2,
                )
                self.assertNotIn(
                    "card_group_memberships",
                    sa.inspect(connection).get_table_names(),
                )
            finally:
                MIGRATION.op = original_op
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
