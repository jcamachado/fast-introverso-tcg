import asyncio
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.grid_renderer import (
    GridCard,
    MAX_CARDS_WITH_DETAILS,
    _fit_grid_detail_text,
    _font,
    _header_layout,
    _layout_for,
    _load_image,
    _format_grid_price,
    create_card_grid,
    is_portuguese_card_language,
)
from app import main
from app.main import CardGridRequest, create_server_card_grid
from app.set_images import SET_IMAGE_DIRECTORY


class GridRendererTests(unittest.TestCase):
    def test_grid_detail_text_keeps_names_that_fit_without_an_ellipsis(self):
        image = Image.new("RGB", (1, 1))
        draw = ImageDraw.Draw(image)
        name = "Card: Display name example"
        font = _font(16, bold=True)
        try:
            width = draw.textbbox((0, 0), name, font=font)[2]
            self.assertEqual(_fit_grid_detail_text(draw, name, font, width), name)
            self.assertTrue(
                _fit_grid_detail_text(draw, name, font, width - 1).endswith("…")
            )
        finally:
            image.close()

    def test_grid_price_always_uses_brazilian_cents_format(self):
        self.assertEqual(
            _format_grid_price(1234.5, "en"),
            "Price: R$ 1.234,50",
        )
        self.assertEqual(
            _format_grid_price(1234.5, "pt-BR"),
            "Preço: R$ 1.234,50",
        )
        self.assertEqual(
            _format_grid_price(None, "en"),
            "Price: R$ N/A",
        )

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

    def test_grid_payload_accepts_text_and_limits_its_length(self):
        payload = CardGridRequest(
            card_ids=list(range(1, 27)),
            description="My grid title",
        )
        self.assertEqual(payload.description, "My grid title")
        self.assertEqual(payload.grid_style.value, "sandy_group")
        dotamengo_payload = CardGridRequest(
            card_ids=list(range(1, 27)),
            grid_style="dotamengo",
        )
        self.assertEqual(dotamengo_payload.grid_style.value, "dotamengo")
        with self.assertRaises(ValidationError):
            CardGridRequest(
                card_ids=list(range(1, 27)),
                description="x" * 301,
            )
        with self.assertRaises(ValidationError):
            CardGridRequest(
                card_ids=list(range(1, 27)),
                grid_style="unknown",
            )

    def test_dotamengo_grid_uses_black_red_palette_and_cracked_frames(self):
        rendered = create_card_grid(
            [GridCard(name="Example", quantity=1, image_path=None, has_image=False)],
            grid_style="dotamengo",
        )
        try:
            colors = {
                color
                for _, color in rendered.image.getcolors(
                    rendered.image.width * rendered.image.height
                )
            }
            self.assertIn((9, 9, 11), colors)
            self.assertIn((169, 14, 36), colors)
            self.assertIn((240, 44, 67), colors)
        finally:
            rendered.image.close()

    def test_grid_draws_set_logo_inside_the_details_plaque(self):
        with TemporaryDirectory() as directory:
            logo_path = Path(directory) / "set-logo.png"
            logo = Image.new("RGBA", (120, 32), "#12e85b")
            logo.save(logo_path)
            logo.close()

            rendered = create_card_grid(
                [
                    GridCard(
                        name="Pikachu",
                        quantity=1,
                        image_path=None,
                        has_image=False,
                        price=3,
                        number="3/17",
                        set_logo_path=logo_path,
                    )
                ]
            )
            try:
                colors = {
                    color
                    for _, color in rendered.image.getcolors(
                        rendered.image.width * rendered.image.height
                    )
                }
                self.assertIn((18, 232, 91), colors)
            finally:
                rendered.image.close()

    def test_server_grid_uses_payload_text_not_group_description(self):
        group = SimpleNamespace(
            id=7,
            description="Group description",
            color="#B91C1C",
        )
        cards = [
            SimpleNamespace(
                id=card_id,
                display_name=None,
                name=f"Card {card_id}",
                quantity=1,
                picture_path=None,
                condition=None,
                value=0,
                number=None,
                language=None,
                holo_type="Reverse Foil",
                holo_pattern="Cosmos",
                card_set=SimpleNamespace(
                    name="POP Series 2",
                    display_card_total=17,
                ),
                group_id=7,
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
            id="owner-uuid",
            username="collector",
            store_name=None,
            instagram_handle=None,
            x_handle=None,
            display_name=None,
            profile_image_path=None,
            grid_language="en",
        )
        payload = CardGridRequest(
            card_ids=list(range(1, 27)),
            group_id=7,
            description="Custom grid text",
            grid_style="dotamengo",
        )
        rendered_options = {}
        rendered_cards = []

        async def capture_render_options(_function, grid_cards, **options):
            rendered_options.update(options)
            rendered_cards.extend(grid_cards)
            raise RuntimeError("stop after capturing render arguments")

        async def call_endpoint():
            with patch.object(
                main,
                "get_owned_card_group",
                new=AsyncMock(return_value=group),
            ), patch.object(
                main,
                "run_in_threadpool",
                side_effect=capture_render_options,
            ):
                with self.assertRaisesRegex(RuntimeError, "capturing"):
                    await create_server_card_grid(payload, db, user)

        asyncio.run(call_endpoint())
        self.assertEqual(rendered_options["description"], "Custom grid text")
        self.assertEqual(rendered_options["grid_style"], "dotamengo")
        self.assertEqual(
            rendered_cards[0].set_logo_path,
            SET_IMAGE_DIRECTORY / "POP Series 2.webp",
        )
        self.assertEqual(rendered_cards[0].holo_type, "Reverse Foil")
        self.assertEqual(rendered_cards[0].holo_pattern, "Cosmos")


if __name__ == "__main__":
    unittest.main()
