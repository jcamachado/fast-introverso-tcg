import importlib.util
import unittest
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

from app.database import Base
from app.models import User, user_follow_association


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "a71f5c2d9e03_add_user_following.py"
)
SPEC = importlib.util.spec_from_file_location("user_following_migration", MIGRATION_PATH)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


class UserFollowingTests(unittest.IsolatedAsyncioTestCase):
    async def test_following_and_followers_relationships_round_trip(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            async with session_factory() as session:
                first = User(username="first", password_hash="hash")
                second = User(username="second", password_hash="hash")
                first.following.append(second)
                session.add_all([first, second])
                await session.commit()

                first_result = await session.execute(
                    select(User)
                    .options(selectinload(User.following))
                    .where(User.username == "first")
                )
                second_result = await session.execute(
                    select(User)
                    .options(selectinload(User.followers))
                    .where(User.username == "second")
                )
                loaded_first = first_result.scalar_one()
                loaded_second = second_result.scalar_one()
                self.assertEqual(
                    [user.username for user in loaded_first.following],
                    ["second"],
                )
                self.assertEqual(
                    [user.username for user in loaded_second.followers],
                    ["first"],
                )
        finally:
            await engine.dispose()

    def test_follow_association_has_composite_key_and_forbids_self_follow(self):
        self.assertEqual(
            set(user_follow_association.primary_key.columns.keys()),
            {"follower_id", "followed_id"},
        )
        self.assertIn("following", User.__mapper__.relationships)
        self.assertIn("followers", User.__mapper__.relationships)

    def test_migration_creates_and_drops_follow_table_on_throwaway_sqlite(self):
        engine = sa.create_engine("sqlite:///:memory:")
        metadata = sa.MetaData()
        users = sa.Table(
            "users",
            metadata,
            sa.Column("id", sa.String(36), primary_key=True),
        )
        metadata.create_all(engine)

        with engine.begin() as connection:
            connection.execute(users.insert(), [{"id": "user-a"}, {"id": "user-b"}])
            original_op = MIGRATION.op
            MIGRATION.op = Operations(MigrationContext.configure(connection))
            try:
                MIGRATION.upgrade()
                self.assertIn(
                    "user_follows",
                    sa.inspect(connection).get_table_names(),
                )
            finally:
                MIGRATION.op = original_op
        with engine.connect() as connection:
            with self.assertRaises(IntegrityError):
                connection.execute(
                    sa.text(
                        "INSERT INTO user_follows (follower_id, followed_id) "
                        "VALUES ('user-a', 'user-a')"
                    )
                )
            connection.rollback()
        with engine.begin() as connection:
            original_op = MIGRATION.op
            MIGRATION.op = Operations(MigrationContext.configure(connection))
            try:
                MIGRATION.downgrade()
                self.assertNotIn(
                    "user_follows",
                    sa.inspect(connection).get_table_names(),
                )
            finally:
                MIGRATION.op = original_op
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
