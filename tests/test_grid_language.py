import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app import main


class GridLanguageProfileTests(unittest.IsolatedAsyncioTestCase):
    def make_user(self):
        return SimpleNamespace(
            id=3,
            username="collector",
            display_name=None,
            store_name=None,
            profile_image_path=None,
            instagram_handle=None,
            x_handle=None,
            grid_language="pt-BR",
        )

    async def test_profile_saves_english_grid_language(self):
        user = self.make_user()
        db = SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock())

        response = await main.update_profile(
            request=object(),
            display_name="Collector",
            store_name="",
            instagram_handle="",
            x_handle="",
            grid_language="en",
            avatar=None,
            db=db,
            current_user=user,
        )

        self.assertEqual(user.grid_language, "en")
        self.assertEqual(response.headers["location"], "/profile?saved=true")
        db.commit.assert_awaited_once()

    async def test_profile_rejects_unsupported_grid_language(self):
        user = self.make_user()
        db = SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock())

        with patch.object(
            main.templates,
            "TemplateResponse",
            return_value=SimpleNamespace(status_code=422),
        ):
            response = await main.update_profile(
                request=object(),
                display_name="Collector",
                store_name="",
                instagram_handle="",
                x_handle="",
                grid_language="ja",
                avatar=None,
                db=db,
                current_user=user,
            )

        self.assertEqual(response.status_code, 422)
        db.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
