import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app import main


class CardFormValueTests(unittest.IsolatedAsyncioTestCase):
    def test_numeric_fields_use_text_inputs_without_spinner_controls(self):
        template_fields = {
            "release-year": Path(
                "app/templates/_card_set_fields.html"
            ).read_text(encoding="utf-8"),
            "hp": Path(
                "app/templates/_card_combat_fields.html"
            ).read_text(encoding="utf-8"),
            "level": Path(
                "app/templates/_card_combat_fields.html"
            ).read_text(encoding="utf-8"),
            "card-owner-id": Path(
                "app/templates/edit.html"
            ).read_text(encoding="utf-8"),
        }

        for field_id, template in template_fields.items():
            with self.subTest(field=field_id):
                tag = re.search(
                    rf"<input(?=[^>]*\bid=\"{re.escape(field_id)}\")[^>]*>",
                    template,
                    re.DOTALL,
                )
                self.assertIsNotNone(tag)
                self.assertIn('type="text"', tag.group(0))
                self.assertNotIn('type="number"', tag.group(0))

    def test_quantity_input_is_half_width(self):
        small_fields = Path(
            "app/templates/_card_small_fields.html"
        ).read_text(encoding="utf-8")
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")

        self.assertIn('class="card-editor-quantity-input"', small_fields)
        self.assertIn(".card-editor-small-fields .card-editor-quantity-input", styles)
        self.assertIn("width: 50%", styles)

    def test_edit_modal_quantity_and_price_inputs_are_digit_sized(self):
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")

        self.assertIn(
            '#cardEditorModal .card-editor-small-fields input[name="value"]',
            styles,
        )
        self.assertIn("width: calc(9ch + 1rem)", styles)
        self.assertIn(
            "#cardEditorModal .card-editor-small-fields .card-editor-quantity-input",
            styles,
        )
        self.assertIn("width: calc(5ch + 1rem)", styles)

    def test_edit_modal_places_quantity_price_rarity_and_holo_fields_together(self):
        template = Path("app/templates/edit.html").read_text(encoding="utf-8")
        set_fields = Path("app/templates/_card_set_fields.html").read_text(
            encoding="utf-8"
        )
        small_fields_source = Path("app/templates/_card_small_fields.html").read_text(
            encoding="utf-8"
        )
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")

        row_start = template.index('class="card-editor-modal-metadata-row"')
        small_fields_include_index = template.index('_card_small_fields.html', row_start)
        holo_fields = template.index('_card_holo_fields.html', row_start)
        self.assertLess(row_start, small_fields_include_index)
        self.assertLess(small_fields_include_index, holo_fields)
        self.assertIn(
            "#cardEditorModal .card-editor-modal-metadata-row {",
            styles,
        )
        self.assertIn("repeat(3, minmax(0, 1fr))", styles)
        self.assertIn("{% set rarity_in_set_row = true %}", template)
        self.assertIn("card-editor-release-condition-row", set_fields)
        self.assertIn("for=\"release-year\"", set_fields)
        self.assertIn("for=\"rarity\"", set_fields)
        self.assertIn(
            "if not rarity_in_set_row|default(false)",
            small_fields_source,
        )
        self.assertIn("font-size: 0.84rem", styles)
        self.assertIn("font-size: 0.9rem", styles)
        self.assertIn("--modal-editor-control-height: 2.3rem", styles)
        self.assertIn("height: var(--modal-editor-control-height)", styles)
        self.assertIn(
            "#cardEditorModal .card-editor-set-fields .card-editor-release-condition-row input",
            styles,
        )

    def test_blank_optional_integer_is_none(self):
        self.assertIsNone(main.parse_optional_form_int("", "Pokédex ID"))
        self.assertIsNone(main.parse_optional_form_int(None, "Pokédex ID"))

    def test_optional_integer_is_parsed(self):
        self.assertEqual(main.parse_optional_form_int(" 42 ", "Pokédex ID"), 42)

    def test_optional_integer_rejects_invalid_values(self):
        with self.assertRaises(HTTPException) as error:
            main.parse_optional_form_int("not-a-number", "Pokédex ID")

        self.assertEqual(error.exception.status_code, 422)

    def test_blank_optional_card_value_defaults_to_zero(self):
        self.assertEqual(main.parse_form_float("", "Value", minimum=0), 0.0)
        self.assertEqual(main.parse_form_float("12.50", "Value", minimum=0), 12.5)

    def test_optional_integer_enforces_minimum(self):
        with self.assertRaises(HTTPException) as error:
            main.parse_optional_form_int("0", "Card owner ID", minimum=1)

        self.assertEqual(error.exception.status_code, 422)

    async def test_edit_with_blank_optional_integers_redirects_to_card_detail(self):
        card_fields = (
            "name display_name language condition artist is_ex is_big_ex is_mega "
            "is_v is_vmax is_vstar is_delta_species is_team_rocket is_shiny "
            "is_radiant is_dark is_light stamp holo_type "
            "card_owner_id energy_types color_value extra_text_name rarity hp "
            "level stage evolves_from evolves_to group_id holo_pattern card_set number "
            "collection_number quantity value extra_data picture_path updated_at"
        ).split()
        card = SimpleNamespace(
            id=12,
            owner_id=7,
            **{field: None for field in card_fields},
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
        )
        current_user = SimpleNamespace(id=7)
        boolean_fields = {
            "is_ex", "is_big_ex", "is_mega", "is_v", "is_vmax", "is_vstar",
            "is_delta_species", "is_team_rocket", "is_shiny", "is_radiant",
            "is_dark", "is_light",
        }
        form_values = {
            field: False if field in boolean_fields else None
            for field in (
                "display_name language condition artist "
                "is_ex is_big_ex is_mega is_v is_vmax is_vstar is_delta_species "
                "is_team_rocket is_shiny is_radiant set_code is_dark is_light "
                "stamp holo_type extra_text_name "
                "group_id holo_pattern collection_name number collection_number "
                "extra_data"
            ).split()
        }
        form_values.update({
            "release_year": "",
            "card_owner_id": "",
            "rarity": "",
            "hp": "",
            "level": "",
        })

        with patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ):
            response = await main.edit_card(
                request=object(),
                card_id=12,
                name="Updated card",
                quantity=1,
                value=0.0,
                picture=None,
                db=db,
                current_user=current_user,
                **form_values,
            )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/cards/12")
        self.assertIsNone(card.card_owner_id)

        with patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ):
            json_response = await main.edit_card(
                request=SimpleNamespace(headers={"accept": "application/json"}),
                card_id=12,
                name="Updated card",
                quantity=1,
                value=0.0,
                picture=None,
                db=db,
                current_user=current_user,
                **form_values,
            )

        self.assertEqual(json_response["id"], 12)
        self.assertEqual(json_response["name"], "Updated card")
        self.assertEqual(json_response["quantity"], 1)
        self.assertIsNone(json_response["group"])
        self.assertEqual(db.commit.await_count, 2)


if __name__ == "__main__":
    unittest.main()
