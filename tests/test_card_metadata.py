import unittest

from app.card_metadata import parse_average_color, parse_energy_types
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


if __name__ == "__main__":
    unittest.main()
