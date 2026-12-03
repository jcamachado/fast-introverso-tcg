import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app import main


class CardFormValueTests(unittest.IsolatedAsyncioTestCase):
    def test_blank_optional_integer_is_none(self):
        self.assertIsNone(main.parse_optional_form_int("", "Pokédex ID"))
        self.assertIsNone(main.parse_optional_form_int(None, "Pokédex ID"))

    def test_optional_integer_is_parsed(self):
        self.assertEqual(main.parse_optional_form_int(" 42 ", "Pokédex ID"), 42)

    def test_optional_integer_rejects_invalid_values(self):
        with self.assertRaises(HTTPException) as error:
            main.parse_optional_form_int("not-a-number", "Pokédex ID")

        self.assertEqual(error.exception.status_code, 422)

    def test_optional_integer_enforces_minimum(self):
        with self.assertRaises(HTTPException) as error:
            main.parse_optional_form_int("0", "Card owner ID", minimum=1)

        self.assertEqual(error.exception.status_code, 422)

    async def test_edit_with_blank_optional_integers_redirects_to_card_detail(self):
        card_fields = (
            "name display_name language pokedex_id evolution_line_id "
            "evolution_line_position condition artist is_ex is_big_ex is_mega "
            "is_v is_vmax is_vstar is_delta_species is_team_rocket is_shiny "
            "is_radiant set_code is_dark is_light release_year stamp holo_type "
            "card_owner_id energy_types average_color extra_text_name rarity hp "
            "level origin_region group_id variant collection_name number "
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
                "display_name language evolution_line_position condition artist "
                "is_ex is_big_ex is_mega is_v is_vmax is_vstar is_delta_species "
                "is_team_rocket is_shiny is_radiant set_code is_dark is_light "
                "stamp holo_type energy_types average_color extra_text_name "
                "group_id variant collection_name number collection_number "
                "extra_data"
            ).split()
        }
        form_values.update({
            "pokedex_id": "",
            "evolution_line_id": "",
            "release_year": "",
            "card_owner_id": "",
            "rarity": "",
            "hp": "",
            "level": "",
            "origin_region": "",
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
        self.assertIsNone(card.pokedex_id)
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
