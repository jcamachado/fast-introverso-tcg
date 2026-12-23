import asyncio
from io import BytesIO
import unittest
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from starlette.datastructures import Headers, UploadFile

from app.main import download_cropped_cards
from app.crop_utils import card_image_extension, card_name_from_filename, is_jpeg_upload


class CropUploadTests(unittest.TestCase):
    def test_card_dimensions_are_shared_with_outline_detection_and_crop(self):
        dimensions = Path("static/card_dimensions.js").read_text(encoding="utf-8")
        worker = Path("static/crop_detection_worker.js").read_text(encoding="utf-8")
        template = Path("app/templates/crop_cards.html").read_text(encoding="utf-8")

        self.assertIn("const widthMm = 63.5", dimensions)
        self.assertIn("const heightMm = 88.9", dimensions)
        self.assertIn("cornerRadiusMm: 3.2", dimensions)
        self.assertIn("maxDetectionAspectRatioError: 0.05", dimensions)
        self.assertIn("maxScreenRotationDegrees: 10", dimensions)
        self.assertIn("minOutlineDimensionPx: 50", dimensions)
        self.assertIn("cardDimensions.aspectRatio", worker)
        self.assertIn("maxAspectRatioError", worker)
        self.assertIn("quadScreenRotationDegrees", worker)
        self.assertIn("minimumQuadSideLength", worker)
        self.assertIn(
            "Every crop edge must be at least ${minOutlineDimensionPx} pixels long.",
            worker,
        )
        self.assertIn("cropOutputWidthPx", worker)
        self.assertIn("cropOutputHeightPx", worker)
        self.assertIn("function expandQuadOutwards", worker)
        self.assertIn("points,\n                2,", worker)
        self.assertIn("cropPoints[0].x, cropPoints[0].y", worker)
        self.assertIn("cv.COLOR_RGBA2HSV", worker)
        self.assertIn("yellowMask", worker)
        self.assertIn("silverMask", worker)
        self.assertIn("scoreColorMaskAlongQuad", worker)
        self.assertIn('label: "Yellow/silver border"', worker)
        self.assertIn("bestBorderColorEvidence", worker)
        self.assertIn("borderColorEvidence:", worker)
        self.assertIn("borderColorEdges", worker)
        original_steps = worker.split("const detectionSteps = [", 1)[1].split(
            "].filter", 1
        )[0]
        self.assertIn('label: "Canny"', original_steps)
        self.assertIn('label: "Sobel"', original_steps)
        self.assertIn('label: "Combined"', original_steps)
        self.assertNotIn("Yellow/silver border", original_steps)
        self.assertIn("const colorBorderStep", worker)
        self.assertIn("hasPreviousDetection", worker)
        self.assertLess(
            template.index("card_dimensions.js"),
            template.index("crop_cards.js"),
        )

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

    def test_download_zip_includes_cropped_and_original_image_formats(self):
        cropped_jpeg = b"\xff\xd8\xffcropped"
        original_png = b"\x89PNG\r\n\x1a\noriginal"
        pictures = [
            UploadFile(
                file=BytesIO(cropped_jpeg),
                filename="Cropped.jpg",
                headers=Headers({"content-type": "image/jpeg"}),
            ),
            UploadFile(
                file=BytesIO(original_png),
                filename="NotDetected.png",
                headers=Headers({"content-type": "image/png"}),
            ),
        ]

        response = asyncio.run(
            download_cropped_cards(
                names=["Cropped", "NotDetected"],
                pictures=pictures,
                current_user=SimpleNamespace(id=1),
            )
        )

        self.assertEqual(response.media_type, "application/zip")
        self.assertEqual(
            response.headers["content-disposition"],
            'attachment; filename="cartas_recortadas.zip"',
        )
        with ZipFile(BytesIO(response.body)) as archive:
            self.assertEqual(archive.namelist(), ["Cropped.jpg", "NotDetected.png"])
            self.assertEqual(archive.read("Cropped.jpg"), cropped_jpeg)
            self.assertEqual(archive.read("NotDetected.png"), original_png)


if __name__ == "__main__":
    unittest.main()
