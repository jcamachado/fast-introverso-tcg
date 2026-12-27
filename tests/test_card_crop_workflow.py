import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app import main


class CardCropWorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_single_card_crop_uses_requested_card_image(self):
        card = SimpleNamespace(
            id=12,
            owner_id="owner-uuid",
            name="Charizard",
            display_name="Charizard ex",
            front_img="uploads/front.jpg",
            picture_path="uploads/front.jpg",
            back_img="uploads/back.jpg",
            gallery=[],
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=MagicMock(return_value=card)
                )
            )
        )
        template_response = MagicMock()

        with (
            patch.object(
                main,
                "get_owned_card_group",
                new=AsyncMock(return_value=None),
            ),
            patch.object(
                main,
                "_resolve_grid_asset_path",
                side_effect=lambda path: Path("/static") / path if path else None,
            ),
            patch.object(main.templates, "TemplateResponse", template_response),
        ):
            await main.crop_card_page(
                request=object(),
                card_id=12,
                image_path="uploads/back.jpg",
                image_slot="back",
                db=db,
                current_user=SimpleNamespace(id="owner-uuid"),
            )

        self.assertEqual(
            template_response.call_args.args[1]["crop_image"],
            "uploads/back.jpg",
        )
        self.assertEqual(
            template_response.call_args.args[1]["crop_image_slot"],
            "back",
        )

    async def test_single_card_crop_rejects_an_image_not_owned_by_the_card(self):
        card = SimpleNamespace(
            id=12,
            owner_id="owner-uuid",
            name="Charizard",
            display_name="Charizard ex",
            front_img="uploads/front.jpg",
            picture_path="uploads/front.jpg",
            back_img="uploads/back.jpg",
            gallery=[],
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=MagicMock(return_value=card)
                )
            )
        )

        with (
            patch.object(
                main,
                "get_owned_card_group",
                new=AsyncMock(return_value=None),
            ),
            patch.object(
                main,
                "_resolve_grid_asset_path",
                side_effect=lambda path: Path("/static") / path if path else None,
            ),
        ):
            with self.assertRaises(main.HTTPException) as error:
                await main.crop_card_page(
                    request=object(),
                    card_id=12,
                    image_path="uploads/another-card.jpg",
                    db=db,
                    current_user=SimpleNamespace(id="owner-uuid"),
                )

        self.assertEqual(error.exception.status_code, 404)

    def test_edit_page_crop_link_tracks_the_selected_card_image(self):
        browser_script = Path("static/card_image_browser.js").read_text(
            encoding="utf-8"
        )
        edit_template = Path("app/templates/edit.html").read_text(encoding="utf-8")
        crop_template = Path("app/templates/crop_cards.html").read_text(
            encoding="utf-8"
        )
        crop_script = Path("static/crop_cards.js").read_text(encoding="utf-8")

        self.assertIn("data-card-crop-link", edit_template)
        self.assertIn(
            'cropUrl.searchParams.set("image_path", selected.path)',
            browser_script,
        )
        self.assertIn(
            'cropUrl.searchParams.set("image_slot", selected.slot)',
            browser_script,
        )
        self.assertIn("'/static/' ~ crop_image", crop_template)
        self.assertIn('id="cropTargetImageSlot"', crop_template)
        self.assertIn(
            'body.append("image_slot", cropTargetImageSlot)',
            crop_script,
        )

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

    def test_bulk_crop_items_offer_editable_ocr_suggested_card_names(self):
        script = Path("static/crop_cards.js").read_text(encoding="utf-8")
        template = Path("app/templates/crop_cards.html").read_text(encoding="utf-8")

        self.assertIn('data-role="cardName"', template)
        self.assertIn('data-role="nameSuggestionStatus"', template)
        self.assertIn("{% if not crop_card %}", template)
        self.assertIn("tesseract.js@5.1.1", template)
        self.assertIn("function cropTopNameBand(blob)", script)
        self.assertIn("bitmap.height * 0.15", script)
        self.assertIn("function cardNameSuggestionFromOcr(data, imageWidth)", script)
        self.assertIn("line.leftText", script)
        self.assertIn("line.rightText", script)
        self.assertIn("const trainerTerms", script)
        self.assertIn("const energyTerms", script)
        self.assertIn("const hasHitPoints", script)
        self.assertIn("worker.recognize(topBand)", script)
        self.assertIn("item.cardNameManuallyEdited", script)
        self.assertIn("item.cardTypeManuallyEdited", script)
        self.assertIn('"card_names"', script)
        self.assertIn(".createWorker(\"eng\")", script)


if __name__ == "__main__":
    unittest.main()
