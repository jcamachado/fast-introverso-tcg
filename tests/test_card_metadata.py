import os
from io import BytesIO
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image
from starlette.datastructures import Headers, UploadFile

from app import main
from app.card_metadata import (
    CARD_CONDITIONS,
    average_image_color,
    parse_average_color,
    parse_card_condition,
    parse_energy_types,
)
from app.models import Card


class CardMetadataTests(unittest.TestCase):
    def test_energy_type_ids_are_parsed_as_unique_positive_integers(self):
        self.assertEqual(parse_energy_types("1, 2, 3"), [1, 2, 3])
        self.assertIsNone(parse_energy_types(""))

        with self.assertRaisesRegex(ValueError, "cannot contain duplicates"):
            parse_energy_types("1, 2, 1")
        with self.assertRaisesRegex(ValueError, "positive integers"):
            parse_energy_types("0, 2")
        with self.assertRaisesRegex(ValueError, "positive integers"):
            parse_energy_types("fire, 2")

    def test_model_rejects_duplicate_energy_type_ids(self):
        with self.assertRaisesRegex(ValueError, "cannot contain duplicates"):
            Card(energy_types=[4, 4])

    def test_average_color_is_normalized_and_validated(self):
        self.assertEqual(parse_average_color("#a1B2c3"), "#A1B2C3")
        self.assertIsNone(parse_average_color(""))

        with self.assertRaisesRegex(ValueError, "#RRGGBB"):
            parse_average_color("A1B2C3")

    def test_card_condition_accepts_only_the_preset_values(self):
        for condition in CARD_CONDITIONS:
            with self.subTest(condition=condition):
                self.assertEqual(parse_card_condition(condition), condition)
        self.assertEqual(parse_card_condition("  Near Mint, NM  "), "Near Mint, NM")
        self.assertIsNone(parse_card_condition(""))

        with self.assertRaisesRegex(ValueError, "available card conditions"):
            parse_card_condition("Lightly Played")

    def test_average_image_color_weights_the_upper_half_twice(self):
        image = Image.new("RGB", (2, 2))
        image.putdata(
            [
                (0, 20, 40),
                (10, 30, 50),
                (255, 220, 200),
                (245, 210, 190),
            ]
        )
        image_bytes = BytesIO()
        image.save(image_bytes, format="PNG")

        self.assertEqual(average_image_color(image_bytes.getvalue()), "#57585F")

    def test_average_image_color_rejects_invalid_images(self):
        with self.assertRaisesRegex(ValueError, "could not be decoded"):
            average_image_color(b"not an image")


class CardImageAssignmentTests(unittest.IsolatedAsyncioTestCase):
    async def test_bulk_image_upload_saves_computed_average_color(self):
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
        self.assertEqual(card.average_color, "#807878")
        self.assertIn("bulk_added=1", response.headers["location"])
        db.commit.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
