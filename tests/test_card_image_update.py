import asyncio
from contextlib import contextmanager
from io import BytesIO
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from starlette.datastructures import Headers, UploadFile

from app.main import update_card_image


@contextmanager
def working_directory(path):
    previous_path = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous_path)


def jpeg_upload(content=b"\xff\xd8\xffcropped"):
    return UploadFile(
        file=BytesIO(content),
        filename="card.jpg",
        headers=Headers({"content-type": "image/jpeg"}),
    )


class CardImageUpdateTests(unittest.TestCase):
    def make_db(self, card):
        return SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
            rollback=AsyncMock(),
        )

    def test_replaces_owned_image_and_recalculates_color_value(self):
        card = SimpleNamespace(
            id=12,
            owner_id=7,
            picture_path="uploads/old.jpg",
            color_value=None,
            updated_at=None,
        )
        db = self.make_db(card)
        user = SimpleNamespace(id=7)

        with tempfile.TemporaryDirectory() as temp_dir, working_directory(temp_dir):
            old_path = Path("static/uploads/old.jpg")
            old_path.parent.mkdir(parents=True)
            old_path.write_bytes(b"old image")
            updated_value = [[18, 52, 86] for _ in range(64)]
            with patch("app.main.calculate_color_value", return_value=updated_value):
                result = asyncio.run(
                    update_card_image(
                        12,
                        jpeg_upload(),
                        db,
                        user,
                        image_slot="front",
                    )
                )

            new_path = Path("static") / result["picture_path"]
            self.assertTrue(new_path.is_file())
            self.assertFalse(old_path.exists())
            self.assertEqual(card.picture_path, result["picture_path"])
            self.assertEqual(card.color_value, updated_value)
            self.assertEqual(result["color_value"], updated_value)
            self.assertEqual(result["card_id"], 12)
            db.commit.assert_awaited_once()
            db.rollback.assert_not_awaited()

    def test_replaces_back_and_gallery_images_in_their_original_slots(self):
        card = SimpleNamespace(
            id=12,
            owner_id=7,
            front_img="uploads/front.jpg",
            picture_path="uploads/front.jpg",
            back_img="uploads/back.jpg",
            gallery=["uploads/gallery-1.jpg", "uploads/gallery-2.jpg"],
            color_value=[["front color"]],
            updated_at=None,
        )
        db = self.make_db(card)
        user = SimpleNamespace(id=7)

        with tempfile.TemporaryDirectory() as temp_dir, working_directory(temp_dir):
            image_paths = [
                "uploads/front.jpg",
                "uploads/back.jpg",
                "uploads/gallery-1.jpg",
                "uploads/gallery-2.jpg",
            ]
            for image_path in image_paths:
                path = Path("static") / image_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"old image")
            original_color_value = card.color_value

            with patch(
                "app.main.calculate_color_value",
                return_value=[[18, 52, 86] for _ in range(64)],
            ):
                back_result = asyncio.run(
                    update_card_image(
                        12,
                        jpeg_upload(),
                        db,
                        user,
                        image_slot="back",
                    )
                )
                gallery_result = asyncio.run(
                    update_card_image(
                        12,
                        jpeg_upload(),
                        db,
                        user,
                        image_slot="gallery:1",
                    )
                )

            self.assertNotEqual(card.back_img, "uploads/back.jpg")
            self.assertEqual(back_result["back_img"], card.back_img)
            self.assertEqual(card.gallery[0], "uploads/gallery-1.jpg")
            self.assertNotEqual(card.gallery[1], "uploads/gallery-2.jpg")
            self.assertEqual(gallery_result["gallery"], card.gallery)
            self.assertEqual(back_result["image_slot"], "back")
            self.assertEqual(gallery_result["image_slot"], "gallery:1")
            self.assertEqual(card.front_img, "uploads/front.jpg")
            self.assertEqual(card.color_value, original_color_value)
            self.assertTrue(Path("static/uploads/front.jpg").is_file())
            self.assertTrue(Path("static/uploads/gallery-1.jpg").is_file())
            self.assertFalse(Path("static/uploads/back.jpg").exists())
            self.assertFalse(Path("static/uploads/gallery-2.jpg").exists())

    def test_rejects_cards_not_owned_by_the_user(self):
        db = self.make_db(None)

        with self.assertRaises(HTTPException) as error:
            asyncio.run(
                update_card_image(
                    12,
                    jpeg_upload(),
                    db,
                    SimpleNamespace(id=7),
                )
            )

        self.assertEqual(error.exception.status_code, 404)
        db.commit.assert_not_awaited()

    def test_rejects_non_jpeg_crop_uploads(self):
        card = SimpleNamespace(id=12, owner_id=7, picture_path=None)
        db = self.make_db(card)
        png_upload = UploadFile(
            file=BytesIO(b"\x89PNG\r\n\x1a\nimage"),
            filename="card.png",
            headers=Headers({"content-type": "image/png"}),
        )

        with self.assertRaises(HTTPException) as error:
            asyncio.run(
                update_card_image(12, png_upload, db, SimpleNamespace(id=7))
            )

        self.assertEqual(error.exception.status_code, 415)
        db.commit.assert_not_awaited()

    def test_failed_commit_rolls_back_and_removes_new_image(self):
        card = SimpleNamespace(
            id=12,
            owner_id=7,
            picture_path=None,
            color_value=None,
            updated_at=None,
        )
        db = self.make_db(card)
        db.commit.side_effect = RuntimeError("database unavailable")

        with tempfile.TemporaryDirectory() as temp_dir, working_directory(temp_dir):
            with patch(
                "app.main.calculate_color_value",
                return_value=[[18, 52, 86] for _ in range(64)],
            ):
                with self.assertRaisesRegex(RuntimeError, "database unavailable"):
                    asyncio.run(
                        update_card_image(
                            12,
                            jpeg_upload(),
                            db,
                            SimpleNamespace(id=7),
                            image_slot="front",
                        )
                    )

            self.assertEqual(list(Path("static/uploads").iterdir()), [])
            db.rollback.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
