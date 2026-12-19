import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app import main


class CardGroupAssignmentTests(unittest.IsolatedAsyncioTestCase):
    async def test_group_ids_are_validated_and_returned_in_selection_order(self):
        binder = SimpleNamespace(id=5, name="Binder")
        favorites = SimpleNamespace(id=2, name="Favorites")
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [binder, favorites])
                )
            )
        )

        groups = await main.get_owned_card_groups(
            db,
            "owner-uuid",
            ["5", "2", "5"],
        )

        self.assertEqual(groups, [binder, favorites])
        db.execute.assert_awaited_once()

    async def test_group_ids_reject_groups_not_owned_by_the_user(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            )
        )

        with self.assertRaises(HTTPException) as error:
            await main.get_owned_card_groups(db, "owner-uuid", ["99"])

        self.assertEqual(error.exception.status_code, 422)

    async def test_selected_cards_are_assigned_to_the_owned_group(self):
        group = SimpleNamespace(id=5, name="Binder", color="#B91C1C")
        cards = [
            SimpleNamespace(id=1, group_id=None, groups=[]),
            SimpleNamespace(id=2, group_id=None, groups=[group]),
        ]
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: cards)
                )
            ),
            commit=AsyncMock(),
        )

        with patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=group)
        ):
            result = await main.add_selected_cards_to_group(
                selected_ids="1,2,2",
                group_id="5",
                db=db,
                current_user=SimpleNamespace(id=7),
            )

        self.assertEqual(result["group_id"], 5)
        self.assertEqual(result["group_name"], "Binder")
        self.assertEqual(result["count"], 2)
        self.assertEqual([card.group_id for card in cards], [5, 5])
        self.assertEqual([card.groups for card in cards], [[group], [group]])
        db.commit.assert_awaited_once()

    async def test_assignment_rejects_cards_not_owned_by_the_user(self):
        group = SimpleNamespace(id=5, name="Binder", color="#B91C1C")
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            ),
            commit=AsyncMock(),
        )

        with patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=group)
        ):
            with self.assertRaises(HTTPException) as error:
                await main.add_selected_cards_to_group(
                    selected_ids="99",
                    group_id="5",
                    db=db,
                    current_user=SimpleNamespace(id=7),
                )

        self.assertEqual(error.exception.status_code, 404)
        db.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
