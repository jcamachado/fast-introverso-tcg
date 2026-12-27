import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app import main
from app.models import Card


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "b3d8e1a7c402_add_card_image_fields.py"
)
SPEC = importlib.util.spec_from_file_location("card_image_fields_migration", MIGRATION_PATH)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


class CardImageFieldsMigrationTests(unittest.TestCase):
    def test_model_has_front_back_and_gallery_image_fields(self):
        columns = Card.__table__.columns
        self.assertIn("front_img", columns)
        self.assertIn("back_img", columns)
        self.assertIn("gallery", columns)
        self.assertNotIn("picture_path", columns)

    def test_gallery_accepts_up_to_three_images(self):
        card = Card(
            name="Pikachu",
            gallery=["uploads/one.jpg", "uploads/two.jpg", "uploads/three.jpg"],
        )
        self.assertEqual(len(card.gallery), 3)
        with self.assertRaisesRegex(ValueError, "at most three"):
            Card(
                name="Pikachu",
                gallery=[
                    "uploads/one.jpg",
                    "uploads/two.jpg",
                    "uploads/three.jpg",
                    "uploads/four.jpg",
                ],
            )

    def test_migration_moves_existing_picture_to_front_and_back(self):
        engine = sa.create_engine("sqlite:///:memory:")
        metadata = sa.MetaData()
        cards = sa.Table(
            "cards",
            metadata,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("picture_path", sa.String(255), nullable=True),
        )
        metadata.create_all(engine)

        with engine.begin() as connection:
            connection.execute(cards.insert(), [
                {"id": 1, "picture_path": "uploads/front.jpg"},
                {"id": 2, "picture_path": None},
            ])
            original_op = MIGRATION.op
            MIGRATION.op = Operations(MigrationContext.configure(connection))
            try:
                MIGRATION.upgrade()
                rows = connection.execute(
                    sa.text(
                        "SELECT id, front_img, back_img, gallery FROM cards ORDER BY id"
                    )
                ).all()
                self.assertEqual(rows[0][0], 1)
                self.assertEqual(rows[0][1], "uploads/front.jpg")
                self.assertIsNone(rows[0][2])
                self.assertIsNone(rows[0][3])
                self.assertEqual(rows[1][0], 2)
                self.assertIsNone(rows[1][1])

                connection.execute(
                    sa.text(
                        "UPDATE cards SET back_img = 'uploads/back.jpg', "
                        "gallery = '[\"uploads/gallery.jpg\"]' WHERE id = 1"
                    )
                )
                MIGRATION.downgrade()
                downgraded_rows = connection.execute(
                    sa.text("SELECT id, picture_path FROM cards ORDER BY id")
                ).all()
                self.assertEqual(
                    downgraded_rows,
                    [(1, "uploads/front.jpg"), (2, None)],
                )
                columns = {
                    column["name"]
                    for column in sa.inspect(connection).get_columns("cards")
                }
                self.assertIn("picture_path", columns)
                self.assertNotIn("front_img", columns)
                self.assertNotIn("back_img", columns)
                self.assertNotIn("gallery", columns)
            finally:
                MIGRATION.op = original_op
        engine.dispose()


class CardGalleryTests(unittest.IsolatedAsyncioTestCase):
    async def test_card_image_browser_list_keeps_front_back_and_gallery_order(self):
        card = SimpleNamespace(
            front_img="uploads/front.jpg",
            picture_path="uploads/front.jpg",
            back_img="uploads/back.jpg",
            gallery=["uploads/g1.jpg", "uploads/g2.jpg"],
        )
        with patch.object(
            main,
            "_resolve_grid_asset_path",
            side_effect=lambda path: Path("/static") / path if path else None,
        ):
            images = main.get_card_image_items(card)

        self.assertEqual(
            [(image["kind"], image["label"]) for image in images],
            [
                ("front", "Front"),
                ("back", "Back"),
                ("gallery", "Gallery 1"),
                ("gallery", "Gallery 2"),
            ],
        )
        self.assertEqual(images[0]["src"], "/static/uploads/front.jpg")
        self.assertEqual(
            [image["slot"] for image in images],
            ["front", "back", "gallery:0", "gallery:1"],
        )

    def test_existing_card_image_views_use_shared_browse_controls(self):
        browser_script = Path("static/card_image_browser.js").read_text(
            encoding="utf-8"
        )
        detail_template = Path("app/templates/card_detail.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("data-card-image-browser", detail_template)
        listing_script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn("window.initializeCardImageBrowsers?.(browser)", listing_script)

        edit_template = Path("app/templates/edit.html").read_text(encoding="utf-8")
        self.assertIn("Card front", edit_template)
        self.assertIn("Card back", edit_template)
        self.assertIn("Card gallery", edit_template)
        self.assertIn("Previous image", browser_script)
        self.assertIn("Next image", browser_script)
        self.assertIn("Choose card image", browser_script)
        self.assertIn("pointerdown", browser_script)

    async def test_gallery_lists_front_back_and_gallery_images_in_order(self):
        card = SimpleNamespace(
            id=12,
            display_name="Pikachu",
            name="Pikachu",
            front_img="uploads/front.jpg",
            back_img="uploads/back.jpg",
            gallery=["uploads/g1.jpg", "uploads/g2.jpg"],
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            )
        )
        with patch.object(
            main.templates, "TemplateResponse", return_value="response"
        ) as template:
            response = await main.card_gallery_page(
                request=SimpleNamespace(headers={"accept": "text/html"}),
                card_id=12,
                db=db,
                current_user=SimpleNamespace(id=7),
            )

        self.assertEqual(response, "response")
        context = template.call_args.args[1]
        images = context["images"]
        self.assertEqual(
            [(image["kind"], image["label"], image["path"]) for image in images],
            [
                ("front", "Front", "uploads/front.jpg"),
                ("back", "Back", "uploads/back.jpg"),
                ("gallery", "Gallery 1", "uploads/g1.jpg"),
                ("gallery", "Gallery 2", "uploads/g2.jpg"),
            ],
        )
        rendered = main.templates.get_template("card_gallery.html").render(
            card=card,
            images=images,
            user=SimpleNamespace(can_admin=False),
            request=None,
        )
        self.assertLess(rendered.index("uploads/front.jpg"), rendered.index("uploads/back.jpg"))
        self.assertIn("Gallery 2", rendered)
        self.assertIn('data-gallery-kind="front"', rendered)

    async def test_gallery_json_lists_image_fields(self):
        card = SimpleNamespace(
            id=12,
            front_img="uploads/front.jpg",
            back_img=None,
            gallery=None,
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            )
        )
        payload = await main.card_gallery_page(
            request=SimpleNamespace(headers={"accept": "application/json"}),
            card_id=12,
            db=db,
            current_user=SimpleNamespace(id=7),
        )
        self.assertEqual(payload["front_img"], "uploads/front.jpg")
        self.assertIsNone(payload["back_img"])
        self.assertEqual(payload["gallery"], [])


if __name__ == "__main__":
    unittest.main()
