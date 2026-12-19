import os
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image, ImageDraw
from starlette.datastructures import Headers, UploadFile

from app import main
from app.card_metadata import (
    CARD_CONDITIONS,
    COLOR_VALUE_COLUMNS,
    POKEMON_ENERGY_TYPES,
    calculate_color_value,
    color_value_proximity,
    order_cards_by_color_proximity,
    _delta_e_2000,
    parse_card_condition,
    parse_energy_types,
)
from app.models import PokemonCard


class CardMetadataTests(unittest.TestCase):
    def test_energy_types_are_parsed_from_the_fixed_type_list(self):
        self.assertEqual(parse_energy_types(["Fire", "Water"]), ["Fire", "Water"])
        self.assertEqual(parse_energy_types(["Dragon"]), ["Dragon"])
        self.assertIn("Dragon", POKEMON_ENERGY_TYPES)
        for energy_type in POKEMON_ENERGY_TYPES:
            with self.subTest(energy_type=energy_type):
                icon = Path(
                    "static/template-imgs/energy-imgs/25px"
                    f"/{energy_type.lower()}.png"
                )
                self.assertTrue(icon.is_file(), icon)
        self.assertIsNone(parse_energy_types(["", None]))
        self.assertEqual(
            parse_energy_types(["Rainbow"], allow_rainbow=True),
            ["Rainbow"],
        )

        with self.assertRaisesRegex(ValueError, "cannot contain duplicates"):
            parse_energy_types(["Fire", "Fire"])
        with self.assertRaisesRegex(ValueError, "at most two"):
            parse_energy_types(["Fire", "Water", "Grass"])
        with self.assertRaisesRegex(ValueError, "available energy types"):
            parse_energy_types(["Fire", "Spark"])
        with self.assertRaisesRegex(ValueError, "available energy types"):
            parse_energy_types(["Rainbow"])

    def test_model_rejects_duplicate_or_unknown_energy_types(self):
        with self.assertRaisesRegex(ValueError, "cannot contain duplicates"):
            PokemonCard(energy_types=["Fire", "Fire"])
        with self.assertRaisesRegex(ValueError, "at most two"):
            PokemonCard(energy_types=["Fire", "Water", "Grass"])
        with self.assertRaisesRegex(ValueError, "available energy types"):
            PokemonCard(energy_types=["Spark"])

    def test_card_condition_accepts_only_the_preset_values(self):
        for condition in CARD_CONDITIONS:
            with self.subTest(condition=condition):
                self.assertEqual(parse_card_condition(condition), condition)
        self.assertEqual(parse_card_condition("  Near Mint, NM  "), "Near Mint, NM")
        self.assertIsNone(parse_card_condition(""))

        with self.assertRaisesRegex(ValueError, "available card conditions"):
            parse_card_condition("Lightly Played")

    def test_color_value_has_a_fixed_column_profile_and_weights_the_upper_half(self):
        top_image = Image.new("RGB", (64, 64), "black")
        bottom_image = Image.new("RGB", (64, 64), "black")
        ImageDraw.Draw(top_image).rectangle((0, 0, 63, 31), fill="red")
        ImageDraw.Draw(bottom_image).rectangle((0, 32, 63, 63), fill="red")
        top_bytes = BytesIO()
        bottom_bytes = BytesIO()
        top_image.save(top_bytes, format="PNG")
        bottom_image.save(bottom_bytes, format="PNG")

        top_value = calculate_color_value(top_bytes.getvalue())
        bottom_value = calculate_color_value(bottom_bytes.getvalue())

        self.assertEqual(len(top_value), COLOR_VALUE_COLUMNS)
        self.assertTrue(all(len(column) == 3 for column in top_value))
        self.assertGreater(top_value[32][0], bottom_value[32][0])

    def test_color_proximity_weights_center_columns_more_than_edges(self):
        base = [[0, 0, 0] for _ in range(COLOR_VALUE_COLUMNS)]
        edge_change = [column.copy() for column in base]
        center_change = [column.copy() for column in base]
        edge_change[0] = [255, 0, 0]
        center_change[32] = [255, 0, 0]

        self.assertEqual(color_value_proximity(base, base), 0)
        self.assertGreater(
            color_value_proximity(base, center_change),
            color_value_proximity(base, edge_change),
        )

    def test_delta_e_2000_matches_a_reference_pair(self):
        distance = _delta_e_2000(
            (50.0, 2.6772, -79.7751),
            (50.0, 0.0, -82.7485),
        )

        self.assertAlmostEqual(distance, 2.0425, places=4)

    def test_color_sort_chains_nearest_cards_and_puts_missing_profiles_last(self):
        black = [[0, 0, 0] for _ in range(COLOR_VALUE_COLUMNS)]
        dark_gray = [[20, 20, 20] for _ in range(COLOR_VALUE_COLUMNS)]
        white = [[255, 255, 255] for _ in range(COLOR_VALUE_COLUMNS)]
        cards = [
            SimpleNamespace(id=1, color_value=black),
            SimpleNamespace(id=2, color_value=white),
            SimpleNamespace(id=3, color_value=dark_gray),
            SimpleNamespace(id=4, color_value=None),
        ]

        ordered = order_cards_by_color_proximity(cards)

        self.assertEqual([card.id for card in ordered], [1, 3, 2, 4])

    def test_color_sort_tries_a_distant_start_for_a_shorter_path(self):
        colors = [
            (250, 161, 80),
            (161, 36, 179),
            (197, 199, 155),
            (184, 135, 97),
            (168, 219, 63),
        ]
        cards = [
            SimpleNamespace(
                id=index + 1,
                color_value=[list(color) for _ in range(COLOR_VALUE_COLUMNS)],
            )
            for index, color in enumerate(colors)
        ]

        ordered = order_cards_by_color_proximity(cards)

        self.assertEqual([card.id for card in ordered], [2, 4, 1, 3, 5])

    def test_color_value_rejects_invalid_images(self):
        with self.assertRaisesRegex(ValueError, "could not be decoded"):
            calculate_color_value(b"not an image")

class CardImageAssignmentTests(unittest.IsolatedAsyncioTestCase):
    async def test_bulk_image_upload_saves_computed_color_value(self):
        image = Image.new("RGB", (2, 1))
        image.putdata([(0, 20, 40), (255, 220, 200)])
        image_bytes = BytesIO()
        image.save(image_bytes, format="PNG")
        picture = UploadFile(
            file=BytesIO(image_bytes.getvalue()),
            filename="Test Card.png",
            headers=Headers({"content-type": "image/png"}),
        )
        db = SimpleNamespace(
            add=Mock(),
            commit=AsyncMock(),
            rollback=AsyncMock(),
        )
        original_directory = os.getcwd()

        with tempfile.TemporaryDirectory() as temporary_directory:
            try:
                os.chdir(temporary_directory)
                with patch.object(
                    main,
                    "get_owned_card_group",
                    new=AsyncMock(return_value=None),
                ):
                    response = await main.add_cards_from_images(
                        pictures=[picture],
                        group_id=None,
                        db=db,
                        current_user=SimpleNamespace(id=7),
                    )
            finally:
                os.chdir(original_directory)

        card = db.add.call_args.args[0]
        self.assertEqual(len(card.color_value), COLOR_VALUE_COLUMNS)
        self.assertLess(card.color_value[0][0], card.color_value[-1][0])
        self.assertIn("bulk_added=1", response.headers["location"])
        db.commit.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
