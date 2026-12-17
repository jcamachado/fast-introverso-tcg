import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app import main


class CardGroupManagementTests(unittest.IsolatedAsyncioTestCase):
    def test_group_list_renders_edit_and_delete_controls(self):
        rendered = main.templates.get_template("groups.html").render(
            request=None,
            user=SimpleNamespace(
                can_admin=False,
                profile_image_path=None,
                display_name=None,
                username="collector",
            ),
            groups=[SimpleNamespace(
                id=7,
                name="Trade Binder",
                description="For trades",
                color="#B91C1C",
            )],
            group_colors=main.CARD_GROUP_COLORS,
            group_color_text=main.CARD_GROUP_TEXT_COLORS,
            updated=False,
            deleted=False,
            group_edit_error=None,
        )

        self.assertIn("Trade Binder", rendered)
        self.assertIn('action="/cards/groups/7/edit"', rendered)
        self.assertIn('action="/cards/groups/7/delete"', rendered)
        self.assertIn('name="return_to_group_list" value="true"', rendered)
        self.assertIn("Save changes", rendered)
        self.assertIn("Delete", rendered)

    async def test_delete_group_removes_legacy_and_many_to_many_memberships(self):
        group = SimpleNamespace(id=7)
        db = SimpleNamespace(
            execute=AsyncMock(),
            delete=AsyncMock(),
            commit=AsyncMock(),
        )
        with patch.object(
            main,
            "get_owned_card_group",
            new=AsyncMock(return_value=group),
        ):
            response = await main.delete_card_group(
                group_id=7,
                db=db,
                current_user=SimpleNamespace(id="owner-uuid"),
            )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cards/groups?deleted=true")
        self.assertEqual(db.execute.await_count, 2)
        db.delete.assert_awaited_once_with(group)
        db.commit.assert_awaited_once()

    async def test_group_list_edit_redirects_back_to_group_list(self):
        group = SimpleNamespace(
            id=7,
            name="Trade Binder",
            description="For trades",
            color="#B91C1C",
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: None)
            ),
            commit=AsyncMock(),
        )
        with patch.object(
            main,
            "get_owned_card_group",
            new=AsyncMock(return_value=group),
        ):
            response = await main.edit_card_group(
                group_id=7,
                group_name="Favorites",
                description="",
                color="#0369A1",
                return_to_group_list=True,
                db=db,
                current_user=SimpleNamespace(id="owner-uuid"),
            )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cards/groups?updated=true")
        self.assertEqual(group.name, "Favorites")
        self.assertEqual(group.description, None)
        self.assertEqual(group.color, "#0369A1")


if __name__ == "__main__":
    unittest.main()
