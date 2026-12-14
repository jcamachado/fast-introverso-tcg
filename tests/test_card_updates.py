import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import HTTPException
from pydantic import ValidationError

from app.card_updates import (
    CardNameUpdate,
    CardQuantityUpdate,
    CardValueUpdate,
    persist_card_name,
    persist_card_quantity,
    persist_card_value,
)


class CardUpdateTests(unittest.TestCase):
    def test_update_payloads_reject_invalid_values(self):
        with self.assertRaises(ValidationError):
            CardQuantityUpdate(quantity=-1)
        with self.assertRaises(ValidationError):
            CardValueUpdate(value=-0.01)

    def test_quantity_zero_is_valid(self):
        self.assertEqual(CardQuantityUpdate(quantity=0).quantity, 0)

    def test_card_name_payload_rejects_empty_or_long_values(self):
        with self.assertRaises(ValidationError):
            CardNameUpdate(name="")
        with self.assertRaises(ValidationError):
            CardNameUpdate(name="x" * 101)

    def test_card_name_update_fills_display_name_when_empty(self):
        card = SimpleNamespace(name="Old Name", display_name=None)
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: card)
            ),
            commit=AsyncMock(),
        )

        result = asyncio.run(persist_card_name(db, 12, "owner-uuid", " New Name "))

        self.assertEqual(result, {"name": "New Name", "display_name": "New Name"})
        self.assertEqual(card.name, "New Name")
        self.assertEqual(card.display_name, "New Name")
        db.commit.assert_awaited_once()

    def test_card_name_update_preserves_existing_display_name(self):
        card = SimpleNamespace(name="Old Name", display_name="Display Label")
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: card)
            ),
            commit=AsyncMock(),
        )

        result = asyncio.run(persist_card_name(db, 12, "owner-uuid", "New Name"))

        self.assertEqual(result, {"name": "New Name", "display_name": "Display Label"})
        self.assertEqual(card.name, "New Name")
        self.assertEqual(card.display_name, "Display Label")

    def test_quantity_update_is_persisted_for_the_owner(self):
        card = SimpleNamespace(quantity=1)
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: card)
            ),
            commit=AsyncMock(),
        )
        user = SimpleNamespace(id=7)

        result = asyncio.run(
            persist_card_quantity(
                db,
                12,
                user.id,
                CardQuantityUpdate(quantity=0).quantity,
            )
        )

        self.assertEqual(result, {"quantity": 0})
        self.assertEqual(card.quantity, 0)
        db.commit.assert_awaited_once()

    def test_value_update_is_persisted(self):
        card = SimpleNamespace(value=0.0)
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: card)
            ),
            commit=AsyncMock(),
        )
        user = SimpleNamespace(id=7)

        result = asyncio.run(
            persist_card_value(
                db,
                12,
                user.id,
                CardValueUpdate(value=10.25).value,
            )
        )

        self.assertEqual(result, {"value": 10.25})
        self.assertEqual(card.value, 10.25)
        db.commit.assert_awaited_once()

    def test_value_update_rejects_cards_not_owned_by_the_user(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: None)
            ),
            commit=AsyncMock(),
        )
        user = SimpleNamespace(id=7)

        with self.assertRaises(HTTPException) as error:
            asyncio.run(
                persist_card_value(
                    db,
                    12,
                    user.id,
                    CardValueUpdate(value=10).value,
                )
            )

        self.assertEqual(error.exception.status_code, 404)
        db.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
