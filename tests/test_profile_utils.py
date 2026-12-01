import unittest

from app.profile_utils import normalize_social_handle, profile_image_extension


class ProfileUtilsTests(unittest.TestCase):
    def test_normalize_social_handle_strips_whitespace_and_at_sign(self):
        self.assertEqual(normalize_social_handle("instagram", " @card.fan "), "card.fan")
        self.assertEqual(normalize_social_handle("x", "@card_fan"), "card_fan")

    def test_normalize_social_handle_allows_blank_optional_handles(self):
        self.assertIsNone(normalize_social_handle("instagram", "  "))

    def test_normalize_social_handle_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            normalize_social_handle("instagram", "card fan")
        with self.assertRaises(ValueError):
            normalize_social_handle("x", "a" * 16)

    def test_profile_image_extension_checks_mime_type_and_signature(self):
        self.assertEqual(
            profile_image_extension("image/jpeg", b"\xff\xd8\xffdata"),
            ".jpg",
        )
        self.assertEqual(
            profile_image_extension("image/png", b"\x89PNG\r\n\x1a\ndata"),
            ".png",
        )
        self.assertEqual(
            profile_image_extension("image/webp", b"RIFFxxxxWEBPdata"),
            ".webp",
        )
        with self.assertRaises(ValueError):
            profile_image_extension("image/jpeg", b"not an image")


if __name__ == "__main__":
    unittest.main()
