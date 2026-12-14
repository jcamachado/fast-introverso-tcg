import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app import main


class CardListFilterTests(unittest.IsolatedAsyncioTestCase):
    async def test_name_sort_uses_the_display_name_with_a_name_fallback(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            )
        )
        with patch.object(
            main, "list_user_card_groups", new=AsyncMock(return_value=[])
        ), patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ), patch.object(main.templates, "TemplateResponse", return_value="response"):
            await main.list_cards(
                request=object(),
                db=db,
                current_user=SimpleNamespace(id=42),
            )

        query = str(db.execute.await_args.args[0])
        self.assertIn("nullif(cards.display_name", query)
        self.assertIn("cards.name ASC", query)

    async def test_sort_field_and_order_are_applied_to_the_card_query(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            )
        )
        with patch.object(
            main, "list_user_card_groups", new=AsyncMock(return_value=[])
        ), patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ), patch.object(
            main.templates, "TemplateResponse", return_value="response"
        ) as template:
            await main.list_cards(
                request=object(),
                sort_by="price",
                sort_order="desc",
                db=db,
                current_user=SimpleNamespace(id=42),
            )

        query = db.execute.await_args.args[0]
        self.assertIn("cards.value DESC", str(query))
        context = template.call_args.args[1]
        self.assertEqual(context["sort_by"], "price")
        self.assertEqual(context["sort_order"], "desc")

    async def test_collection_sort_uses_the_associated_card_set(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            )
        )
        with patch.object(
            main, "list_user_card_groups", new=AsyncMock(return_value=[])
        ), patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ), patch.object(main.templates, "TemplateResponse", return_value="response"):
            await main.list_cards(
                request=object(),
                sort_by="collection",
                db=db,
                current_user=SimpleNamespace(id=42),
            )

        query = str(db.execute.await_args.args[0])
        self.assertIn("LEFT OUTER JOIN card_sets", query)
        self.assertIn("card_sets.name ASC", query)

    async def test_color_sort_loads_cards_before_computing_proximity(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            )
        )
        with patch.object(
            main, "list_user_card_groups", new=AsyncMock(return_value=[])
        ), patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ), patch.object(main.templates, "TemplateResponse", return_value="response"):
            await main.list_cards(
                request=object(),
                sort_by="color",
                db=db,
                current_user=SimpleNamespace(id=42),
            )

        query = str(db.execute.await_args.args[0])
        self.assertIn("cards.id ASC", query)

    async def test_ungrouped_filter_returns_only_cards_without_a_group(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [])
                )
            )
        )
        current_user = SimpleNamespace(id=42)

        with patch.object(
            main, "list_user_card_groups", new=AsyncMock(return_value=[])
        ), patch.object(
            main, "get_owned_card_group", new=AsyncMock()
        ) as get_group, patch.object(
            main.templates, "TemplateResponse", return_value="response"
        ) as template:
            response = await main.list_cards(
                request=object(),
                group_id="ungrouped",
                db=db,
                current_user=current_user,
            )

        self.assertEqual(response, "response")
        query = db.execute.await_args.args[0]
        self.assertIn("cards.group_id IS NULL", str(query))
        get_group.assert_not_awaited()
        context = template.call_args.args[1]
        self.assertTrue(context["show_ungrouped"])
        self.assertIsNone(context["selected_group"])


if __name__ == "__main__":
    unittest.main()
