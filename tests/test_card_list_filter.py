import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app import main


class CardListFilterTests(unittest.IsolatedAsyncioTestCase):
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
