import os
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from PIL import Image
from starlette.datastructures import Headers, UploadFile

from app import main


@contextmanager
def working_directory(path):
    previous_path = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous_path)


def image_upload(image_format="JPEG"):
    image = Image.new("RGB", (64, 90), "navy")
    output = BytesIO()
    image.save(output, format=image_format)
    extension = {"JPEG": "jpg", "PNG": "png"}[image_format]
    content_type = {"JPEG": "image/jpeg", "PNG": "image/png"}[image_format]
    return UploadFile(
        file=BytesIO(output.getvalue()),
        filename=f"back.{extension}",
        headers=Headers({"content-type": content_type}),
    )


def card_fields(**overrides):
    fields = (
        "name display_name language condition artist is_ex is_big_ex is_mega "
        "is_v is_vmax is_vstar is_delta_species is_team_rocket is_shiny "
        "is_radiant is_dark is_light stamp holo_type "
        "card_owner_id energy_types color_value extra_text_name rarity hp "
        "level stage evolves_from evolves_to group_id holo_pattern card_set number "
        "collection_number quantity value extra_data picture_path updated_at "
        "back_img gallery card_type"
    ).split()
    values = {field: None for field in fields}
    values.update(id=12, owner_id=7, card_type="pokemon", quantity=1, value=0)
    values.update(overrides)
    return SimpleNamespace(**values)


def form_values(**overrides):
    values = {
        field: None
        for field in (
            "display_name language condition artist "
            "is_ex is_big_ex is_mega is_v is_vmax is_vstar is_delta_species "
            "is_team_rocket is_shiny is_radiant set_code is_dark is_light "
            "stamp holo_type extra_text_name "
            "group_id holo_pattern collection_name number collection_number "
            "extra_data"
        ).split()
    }
    values.update({
        "release_year": "",
        "card_owner_id": "",
        "rarity": "",
        "hp": "",
        "level": "",
    })
    values.update(overrides)
    return values


class CardBackImageUploadTests(unittest.IsolatedAsyncioTestCase):
    async def test_edit_card_replaces_gallery_with_multiple_uploaded_images(self):
        card = card_fields(
            picture_path="uploads/front.jpg",
            back_img="uploads/back.jpg",
            gallery=["uploads/old-gallery.jpg"],
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
        )

        with tempfile.TemporaryDirectory() as temp_dir, working_directory(temp_dir):
            old_gallery = Path("static/uploads/old-gallery.jpg")
            old_gallery.parent.mkdir(parents=True)
            old_gallery.write_bytes(b"old gallery image")

            with patch.object(
                main, "get_owned_card_group", new=AsyncMock(return_value=None)
            ):
                response = await main.edit_card(
                    request=SimpleNamespace(headers={"accept": "application/json"}),
                    card_id=12,
                    name="Updated card",
                    quantity=1,
                    value=0.0,
                    picture=None,
                    back_picture=None,
                    gallery_pictures=[image_upload("JPEG"), image_upload("PNG")],
                    db=db,
                    current_user=SimpleNamespace(id=7),
                    **form_values(),
                )

            self.assertEqual(len(response["gallery"]), 2)
            self.assertEqual(response["gallery"], card.gallery)
            self.assertTrue(
                all((Path("static") / path).is_file() for path in card.gallery)
            )
            self.assertFalse(old_gallery.exists())
            self.assertEqual(card.picture_path, "uploads/front.jpg")
            self.assertEqual(card.back_img, "uploads/back.jpg")
            db.commit.assert_awaited_once()

    async def test_edit_card_saves_back_image_and_replaces_old_back(self):
        card = card_fields(back_img="uploads/old-back.jpg")
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
        )

        with tempfile.TemporaryDirectory() as temp_dir, working_directory(temp_dir):
            old_back = Path("static/uploads/old-back.jpg")
            old_back.parent.mkdir(parents=True)
            old_back.write_bytes(b"old back")

            with patch.object(
                main, "get_owned_card_group", new=AsyncMock(return_value=None)
            ):
                response = await main.edit_card(
                    request=SimpleNamespace(headers={"accept": "application/json"}),
                    card_id=12,
                    name="Updated card",
                    quantity=1,
                    value=0.0,
                    picture=None,
                    back_picture=image_upload(),
                    db=db,
                    current_user=SimpleNamespace(id=7),
                    **form_values(),
                )

            self.assertEqual(response["back_img"], card.back_img)
            self.assertTrue(card.back_img.startswith("uploads/"))
            self.assertTrue((Path("static") / card.back_img).is_file())
            self.assertFalse(old_back.exists())
            db.commit.assert_awaited_once()

    async def test_edit_card_keeps_existing_back_image_when_no_upload(self):
        card = card_fields(back_img="uploads/existing-back.jpg")
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
        )
        with patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ):
            response = await main.edit_card(
                request=SimpleNamespace(headers={"accept": "application/json"}),
                card_id=12,
                name="Updated card",
                quantity=1,
                value=0.0,
                picture=None,
                back_picture=None,
                db=db,
                current_user=SimpleNamespace(id=7),
                **form_values(),
            )

        self.assertEqual(response["back_img"], "uploads/existing-back.jpg")
        self.assertEqual(card.back_img, "uploads/existing-back.jpg")

    async def test_edit_card_accepts_back_image_with_generic_content_type(self):
        card = card_fields(back_img=None)
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
        )
        upload = image_upload()
        upload.headers = Headers({"content-type": "application/octet-stream"})

        with tempfile.TemporaryDirectory() as temp_dir, working_directory(temp_dir):
            with patch.object(
                main, "get_owned_card_group", new=AsyncMock(return_value=None)
            ):
                response = await main.edit_card(
                    request=SimpleNamespace(headers={"accept": "application/json"}),
                    card_id=12,
                    name="Updated card",
                    quantity=1,
                    value=0.0,
                    picture=None,
                    back_picture=upload,
                    db=db,
                    current_user=SimpleNamespace(id=7),
                    **form_values(),
                )

            self.assertEqual(response["back_img"], card.back_img)
            self.assertTrue(card.back_img.endswith(".jpg"))
            self.assertTrue((Path("static") / card.back_img).is_file())

    async def test_edit_card_rejects_undecodable_back_image(self):
        card = card_fields(back_img="uploads/existing-back.jpg")
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
        )
        bad_upload = UploadFile(
            file=BytesIO(b"\xff\xd8\xffnot-a-real-image"),
            filename="back.jpg",
            headers=Headers({"content-type": "image/jpeg"}),
        )

        with patch.object(
            main, "get_owned_card_group", new=AsyncMock(return_value=None)
        ):
            with self.assertRaises(HTTPException) as error:
                await main.edit_card(
                    request=object(),
                    card_id=12,
                    name="Updated card",
                    quantity=1,
                    value=0.0,
                    picture=None,
                    back_picture=bad_upload,
                    db=db,
                    current_user=SimpleNamespace(id=7),
                    **form_values(),
                )

        self.assertEqual(error.exception.status_code, 415)
        self.assertEqual(card.back_img, "uploads/existing-back.jpg")
        db.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
