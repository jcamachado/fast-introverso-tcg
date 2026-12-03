import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app import main


class CardDeleteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.card = SimpleNamespace(picture_path=None)
        self.db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: self.card
                )
            ),
            delete=AsyncMock(),
            commit=AsyncMock(),
        )
        self.user = SimpleNamespace(id=7)

    async def test_ajax_delete_returns_deleted_card_id_after_commit(self):
        response = await main.delete_card(
            card_id=12,
            request=SimpleNamespace(headers={"accept": "application/json"}),
            db=self.db,
            current_user=self.user,
        )

        self.assertEqual(response, {"deleted_id": 12})
        self.db.delete.assert_awaited_once_with(self.card)
        self.db.commit.assert_awaited_once()

    async def test_regular_form_delete_keeps_redirect_behavior(self):
        response = await main.delete_card(
            card_id=12,
            request=SimpleNamespace(headers={"accept": "text/html"}),
            db=self.db,
            current_user=self.user,
        )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cards")


if __name__ == "__main__":
    unittest.main()
