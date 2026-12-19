import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app import main


class CardCropWorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_add_images_redirects_to_shared_crop_tool_and_keeps_group(self):
        selected_group = SimpleNamespace(id=42)
        db = SimpleNamespace()
        user = SimpleNamespace(id="owner-uuid")

        with patch.object(
            main,
            "get_owned_card_group",
            new=AsyncMock(return_value=selected_group),
        ):
            response = await main.add_images_page(
                request=object(),
                group_id="42",
                db=db,
                current_user=user,
            )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cards/crop_card?group_id=42")

    def test_batch_crop_form_carries_selected_group_into_save_request(self):
        script = Path("static/crop_cards.js").read_text(encoding="utf-8")
        template = Path("app/templates/crop_cards.html").read_text(encoding="utf-8")

        self.assertIn('id="cropTargetGroupId"', template)
        self.assertIn('formData.append("group_id", cropTargetGroupId)', script)
        self.assertIn('accept="image/jpeg,image/png,image/webp" multiple', template)

    def test_each_crop_item_can_select_its_card_type_defaulting_to_pokemon(self):
        script = Path("static/crop_cards.js").read_text(encoding="utf-8")
        template = Path("app/templates/crop_cards.html").read_text(encoding="utf-8")

        self.assertIn('data-role="cardType"', template)
        self.assertIn('<option value="pokemon" selected>Pokémon</option>', template)
        self.assertIn('<option value="trainer">Trainer</option>', template)
        self.assertIn('<option value="energy">Energy</option>', template)
        self.assertIn('cardType: "pokemon"', script)
        self.assertIn("item.cardType = elements.cardType.value", script)
        self.assertIn('"card_types"', script)


if __name__ == "__main__":
    unittest.main()
