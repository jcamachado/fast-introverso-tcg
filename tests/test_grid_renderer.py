import asyncio
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock

from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.grid_renderer import (
    GridCard,
    MAX_CARDS_WITH_DETAILS,
    _header_layout,
    _layout_for,
    _load_image,
    create_card_grid,
    is_portuguese_card_language,
)
from app.main import CardGridRequest, create_server_card_grid


class GridRendererTests(unittest.TestCase):
    def test_grid_displays_price_details_for_up_to_25_cards(self):
        self.assertEqual(MAX_CARDS_WITH_DETAILS, 25)

    def test_grid_layout_reserves_space_for_price_details(self):
        layout = _layout_for(
            1,
            320,
            "",
            "",
            "",
            "",
            "pt-BR",
            True,
        )
        self.assertEqual(layout.cell_height, layout.card_image_height + 112)

    def test_grid_recognizes_portuguese_card_languages(self):
        for language in ("pt", "pt-BR", "Português (Brasil)", "Portuguese"):
            with self.subTest(language=language):
                self.assertTrue(is_portuguese_card_language(language))

        self.assertFalse(is_portuguese_card_language("English"))

    def test_grid_language_localizes_the_store_caption(self):
        image = Image.new("RGB", (1, 1))
        draw = ImageDraw.Draw(image)
        try:
            portuguese = _header_layout(
                draw,
                1000,
                9,
                1,
                "",
                "My Store",
                "",
                "",
                "pt-BR",
            )
            english = _header_layout(
                draw,
                1000,
                9,
                1,
                "",
                "My Store",
                "",
                "",
                "en",
            )
        finally:
            image.close()

        self.assertIn("Lojinha: My Store", portuguese.detail_lines)
        self.assertIn("Store: My Store", english.detail_lines)

    def test_large_card_source_is_downsampled_to_render_dimensions(self):
        with TemporaryDirectory() as directory:
            image_path = Path(directory) / "card.jpg"
            source = Image.new("RGB", (1600, 2240), "#2c5aa0")
            source.save(image_path)
            source.close()

            rendered_image = _load_image(image_path, (320, 448))
            if rendered_image is None:
                self.fail("Expected the card image to load.")
            self.assertLessEqual(rendered_image.width, 320)
            self.assertLessEqual(rendered_image.height, 448)
            rendered_image.close()

    def test_backend_grid_uses_source_resolution_and_reports_missing_images(self):
        with TemporaryDirectory() as directory:
            image_path = Path(directory) / "card.png"
            source = Image.new("RGB", (640, 896), "#2c5aa0")
            source.save(image_path)
            source.close()
            conditions = (
                "Very Damaged, DD",
                "Damaged, D",
                "Highly Played, HP",
                "Mildly Played, MP",
                "Softly Played, SP",
                "Near Mint, NM",
                "Mint, M",
            )
            cards = [
                GridCard(
                    name=f"Card {index}",
                    quantity=0 if index == 0 else 2,
                    image_path=image_path if index != 1 else Path(directory) / "missing.png",
                    has_image=True,
                    condition=conditions[index] if index < len(conditions) else None,
                )
                for index in range(26)
            ]

            result = create_card_grid(
                cards,
                description="Collection grid",
                profile_name="Collector",
            )
            try:
                self.assertEqual((result.columns, result.rows), (6, 5))
                self.assertGreater(result.image.width, 320 * result.columns)
                self.assertEqual(result.failed_image_count, 1)
                rendered_colors = {
                    color
                    for _, color in result.image.getcolors(
                        result.image.width * result.image.height
                    )
                }
                self.assertTrue(
                    {
                        (139, 0, 0),
                        (255, 0, 0),
                        (255, 165, 0),
                        (255, 255, 0),
                        (0, 100, 0),
                        (144, 238, 144),
                        (0, 0, 255),
                    }.issubset(rendered_colors)
                )
            finally:
                result.image.close()

    def test_endpoint_accepts_more_than_25_cards_and_returns_png(self):
        cards = [
            SimpleNamespace(
                id=card_id,
                name=f"Card {card_id}",
                display_name=None,
                quantity=1,
                picture_path=None,
                group_id=None,
                condition="Very Damaged, DD" if card_id == 1 else None,
            )
            for card_id in range(1, 27)
        ]
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: cards)
                )
            )
        )
        user = SimpleNamespace(
            id=5,
            username="collector",
            display_name="Collector",
            store_name=None,
            instagram_handle=None,
            x_handle=None,
            profile_image_path=None,
        )
        payload = CardGridRequest(card_ids=list(range(1, 27)))

        async def create_and_read():
            response = await create_server_card_grid(payload, db, user)
            body = b"".join(
                [chunk async for chunk in response.body_iterator]
            )
            return response, body

        response, body = asyncio.run(create_and_read())
        self.assertEqual(response.media_type, "image/png")
        self.assertEqual(response.headers["x-grid-columns"], "6")
        self.assertEqual(response.headers["x-grid-rows"], "5")
        self.assertTrue(body.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(BytesIO(body)) as rendered_grid:
            rendered_colors = {
                color
                for _, color in rendered_grid.getcolors(
                    rendered_grid.width * rendered_grid.height
                )
            }
        self.assertIn((139, 0, 0), rendered_colors)

    def test_endpoint_rejects_client_sized_grids(self):
        with self.assertRaises(ValidationError):
            CardGridRequest(card_ids=list(range(1, 26)))


if __name__ == "__main__":
    unittest.main()
