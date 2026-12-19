import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import HTTPException
from pydantic import ValidationError

from app.card_updates import (
    BulkCardUpdate,
    CardNameUpdate,
    CardQuantityUpdate,
    CardValueUpdate,
    persist_card_name,
    persist_bulk_card_update,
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

    def test_bulk_update_payload_allows_only_optional_condition_and_value(self):
        payload = BulkCardUpdate(card_ids=[1, 2], condition=None, value=0)

        self.assertEqual(payload.card_ids, [1, 2])
        self.assertIsNone(payload.condition)
        self.assertEqual(payload.value, 0)
        self.assertIsNone(payload.group_id)
        with self.assertRaises(ValidationError):
            BulkCardUpdate(card_ids=[], value=2)
        with self.assertRaises(ValidationError):
            BulkCardUpdate(card_ids=[1], value=-0.01)
        with self.assertRaises(ValidationError):
            BulkCardUpdate(card_ids=[1], group_id=0)

    def test_bulk_update_changes_only_non_empty_fields(self):
        cards = [
            SimpleNamespace(condition="Damaged, D", value=12.5),
            SimpleNamespace(condition="Near Mint, NM", value=8.0),
        ]
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: cards)
                )
            ),
            commit=AsyncMock(),
        )

        result = asyncio.run(
            persist_bulk_card_update(
                db,
                [1, 2],
                "owner-uuid",
                value=0,
            )
        )

        self.assertEqual(result["count"], 2)
        self.assertIsNone(result["condition"])
        self.assertEqual(result["value"], 0)
        self.assertEqual([card.condition for card in cards], ["Damaged, D", "Near Mint, NM"])
        self.assertEqual([card.value for card in cards], [0, 0])
        db.commit.assert_awaited_once()

    def test_bulk_update_can_add_cards_to_a_group_without_duplicating_membership(self):
        group = SimpleNamespace(id=7, name="Favorites")
        cards = [
            SimpleNamespace(condition="Near Mint, NM", value=3.0, group_id=None, groups=[]),
            SimpleNamespace(
                condition="Near Mint, NM", value=3.0, group_id=7, groups=[group]
            ),
        ]
        db = SimpleNamespace(
            execute=AsyncMock(
                side_effect=[
                    SimpleNamespace(scalar_one_or_none=lambda: group),
                    SimpleNamespace(
                        scalars=lambda: SimpleNamespace(all=lambda: cards)
                    ),
                ]
            ),
            commit=AsyncMock(),
        )

        result = asyncio.run(
            persist_bulk_card_update(
                db,
                [1, 2],
                "owner-uuid",
                group_id=7,
            )
        )

        self.assertEqual(result["group_id"], 7)
        self.assertEqual(result["group_name"], "Favorites")
        self.assertEqual(result["count"], 2)
        self.assertEqual([card.group_id for card in cards], [7, 7])
        self.assertEqual([card.groups for card in cards], [[group], [group]])
        db.commit.assert_awaited_once()

    def test_bulk_update_rejects_a_group_the_user_does_not_own(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: None)
            ),
            commit=AsyncMock(),
        )

        with self.assertRaises(HTTPException) as error:
            asyncio.run(
                persist_bulk_card_update(
                    db,
                    [1],
                    "owner-uuid",
                    group_id=99,
                )
            )

        self.assertEqual(error.exception.status_code, 422)
        db.commit.assert_not_awaited()

    def test_bulk_update_requires_a_field_and_rejects_duplicate_ids(self):
        db = SimpleNamespace(execute=AsyncMock(), commit=AsyncMock())

        with self.assertRaises(HTTPException) as no_fields:
            asyncio.run(persist_bulk_card_update(db, [1], "owner-uuid"))
        self.assertEqual(no_fields.exception.status_code, 422)

        with self.assertRaises(HTTPException) as duplicate:
            asyncio.run(
                persist_bulk_card_update(
                    db,
                    [1, 1],
                    "owner-uuid",
                    condition="Near Mint, NM",
                )
            )
        self.assertEqual(duplicate.exception.status_code, 422)
        db.execute.assert_not_awaited()

    def test_bulk_update_rejects_cards_not_owned_by_the_user(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            ),
            commit=AsyncMock(),
        )

        with self.assertRaises(HTTPException) as error:
            asyncio.run(
                persist_bulk_card_update(
                    db,
                    [99],
                    "owner-uuid",
                    condition="Near Mint, NM",
                )
            )
        self.assertEqual(error.exception.status_code, 404)
        db.commit.assert_not_awaited()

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
