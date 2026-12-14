import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from app.main import get_or_create_card_set
from app.models import Card, CardSet


class CardSetTests(unittest.IsolatedAsyncioTestCase):
    def test_set_fields_live_on_card_set_and_cards_reference_it(self):
        self.assertIn("card_set_id", Card.__table__.columns)
        self.assertNotIn("collection_name", Card.__table__.columns)
        self.assertNotIn("set_code", Card.__table__.columns)
        self.assertIn("release_year", Card.__table__.columns)
        for field in (
            "name",
            "code",
            "language",
            "display_card_total",
            "real_card_total",
            "release_year",
            "list_of_images",
        ):
            with self.subTest(field=field):
                self.assertIn(field, CardSet.__table__.columns)
        card_set = CardSet(name="Test", total_number=100, real_total_number=110)
        self.assertEqual(card_set.display_card_total, 100)
        self.assertEqual(card_set.real_card_total, 110)

    async def test_resolver_creates_a_set_from_legacy_form_fields(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: None)
            ),
            add=Mock(),
            flush=AsyncMock(),
        )

        card_set = await get_or_create_card_set(
            db,
            name="Base Set",
            code="base1",
            language="English",
            release_year=1999,
            total_number=180,
            real_total_number=200,
        )

        self.assertIsInstance(card_set, CardSet)
        self.assertEqual(card_set.name, "Base Set")
        self.assertEqual(card_set.code, "base1")
        self.assertEqual(card_set.language, "English")
        self.assertEqual(card_set.release_year, 1999)
        self.assertEqual(card_set.total_number, 180)
        self.assertEqual(card_set.real_total_number, 200)
        self.assertEqual(card_set.list_of_images, [])
        db.add.assert_called_once_with(card_set)
        db.flush.assert_awaited_once()

    async def test_blank_set_fields_do_not_create_a_set(self):
        db = SimpleNamespace(execute=AsyncMock(), add=Mock(), flush=AsyncMock())

        card_set = await get_or_create_card_set(
            db,
            name=" ",
            code="",
            language="English",
            release_year=1999,
        )

        self.assertIsNone(card_set)
        db.execute.assert_not_awaited()
        db.add.assert_not_called()


if __name__ == "__main__":
    unittest.main()
