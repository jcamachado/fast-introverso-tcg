import unittest

from app.crop_utils import card_image_extension, card_name_from_filename, is_jpeg_upload


class CropUploadTests(unittest.TestCase):
    def test_card_name_uses_filename_without_path_or_extension(self):
        self.assertEqual(
            card_name_from_filename(r"C:\cards\Pikachu V.jpg"),
            "Pikachu V",
        )

    def test_card_name_is_limited_to_card_name_column_length(self):
        self.assertEqual(len(card_name_from_filename(f"{'A' * 110}.jpg")), 100)

    def test_card_name_rejects_empty_filename(self):
        with self.assertRaises(ValueError):
            card_name_from_filename("")

    def test_jpeg_upload_requires_jpeg_type_and_signature(self):
        self.assertTrue(is_jpeg_upload("image/jpeg", b"\xff\xd8\xffpayload"))
        self.assertFalse(is_jpeg_upload("image/png", b"\xff\xd8\xffpayload"))
        self.assertFalse(is_jpeg_upload("image/jpeg", b"not an image"))

    def test_card_image_extension_checks_supported_formats_and_signatures(self):
        self.assertEqual(
            card_image_extension("image/jpeg", b"\xff\xd8\xffdata"),
            ".jpg",
        )
        self.assertEqual(
            card_image_extension("image/png", b"\x89PNG\r\n\x1a\ndata"),
            ".png",
        )
        self.assertEqual(
            card_image_extension("image/webp", b"RIFFxxxxWEBPdata"),
            ".webp",
        )
        with self.assertRaises(ValueError):
            card_image_extension("image/jpeg", b"not an image")


if __name__ == "__main__":
    unittest.main()
