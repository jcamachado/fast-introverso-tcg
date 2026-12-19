import os
import re
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from starlette.datastructures import Headers, UploadFile

from app import main
from app.crop_utils import (
    CardFilenameMetadata,
    card_name_from_filename,
    parse_card_filename,
)


class CardFilenameDetectionTests(unittest.IsolatedAsyncioTestCase):
    def test_editor_parses_card_filename_metadata_and_filters_sets(self):
        script = Path("static/card_editor.js").read_text(encoding="utf-8")
        create_template = Path("app/templates/create.html").read_text(encoding="utf-8")

        self.assertIn("parseCardFilename", script)
        self.assertIn(".replace(/_/g, \" \")", script)
        self.assertIn(
            r"/^(.+?)[\s_]*(\d+)\s*[_-]\s*(\d+)(?:[\s_]+(\d+(?:[.,]\d+)?))?$/",
            script,
        )
        self.assertIn("#pokemon-name-options", script)
        self.assertIn("#card-name", script)
        self.assertIn("#number-in-set", script)
        self.assertIn("#total-number", script)
        self.assertIn("#value", script)
        self.assertIn("parsed.price", script)
        self.assertIn("applyTotalSuggestionFilter", script)
        self.assertIn("option.dataset.displayTotal", script)
        self.assertIn(
            'setNameInput.addEventListener("focus", showSetSuggestions)',
            script,
        )
        self.assertIn(
            'setNameInput.addEventListener("click", showSetSuggestions)',
            script,
        )
        self.assertIn("function renderSetSuggestions()", script)
        self.assertIn("function selectSetSuggestion(option)", script)
        self.assertIn("setNameInput.value = option.value", script)
        self.assertIn("function setSuggestionMeta(option)", script)
        self.assertIn('setNameInput.removeAttribute("list")', script)
        self.assertIn("option.dataset.releaseYear", script)
        self.assertIn("function bindSetSuggestionDocumentListener()", script)
        self.assertIn("setSuggestionDocumentListenerBound", script)
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")
        self.assertIn(".card-editor-set-suggestions", styles)
        self.assertIn(".card-editor-set-suggestion-meta", styles)
        self.assertIn("initializeCardFilenameDetection(root)", script)
        self.assertIn('input[type="file"][name="picture"]', script)
        self.assertIn("window.applyCardFilenameDetection", script)
        self.assertIn("applyCardFilenameOrNameDetection", script)
        self.assertIn(
            'root.querySelector("#card-name")?.value',
            script,
        )
        self.assertIn("applyCardFilenameDetection?.(pictureInput.form", create_template)
        self.assertLess(
            create_template.index("clearMatchedCard();"),
            create_template.index("window.applyCardFilenameDetection?."),
        )
        self.assertIn("data-card-filename-detect-on-upload", create_template)
        self.assertIn('id="cardFilenameDetectionStatus"', create_template)
        self.assertIn("if (!autoDetect) continue;", script)
        self.assertIn("#detectCardButton", script)
        self.assertIn("|| document.querySelector(", script)

        cards_script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn("function moveDetectCardControlsToModalHeader(form)", cards_script)
        self.assertIn('controls.dataset.detectCardHeader = "true"', cards_script)
        self.assertIn("cardEditorModalTitle.after(controls)", cards_script)
        self.assertIn("moveDetectCardControlsToModalHeader(form);", cards_script)
        self.assertGreaterEqual(
            cards_script.count("removeDetectCardControlsFromModalHeader();"),
            3,
        )

    def test_filename_extension_stripping_keeps_dots_in_card_names(self):
        script = Path("static/card_editor.js").read_text(encoding="utf-8")
        crop_script = Path("static/crop_cards.js").read_text(encoding="utf-8")
        python_utils = Path("app/crop_utils.py").read_text(encoding="utf-8")

        self.assertIn(r"/\.[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*$/", script)
        self.assertIn(r"/\.[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*$/", crop_script)
        self.assertIn(r'r"\.[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*$"', python_utils)
        self.assertEqual(
            parse_card_filename("Mr. Mime 25-110.jpg"),
            CardFilenameMetadata("Mr. Mime", "25", "110"),
        )
        self.assertEqual(
            parse_card_filename("Mr. Mime 25-110"),
            CardFilenameMetadata("Mr. Mime", "25", "110"),
        )
        self.assertEqual(
            parse_card_filename("Mr. Mime.jpg"),
            CardFilenameMetadata("Mr. Mime"),
        )

    def test_edit_page_has_manual_detect_button_without_auto_detection(self):
        edit_template = Path("app/templates/edit.html").read_text(encoding="utf-8")
        form_start = edit_template.index('<form class="card-editor-form"')
        button = edit_template.index('id="detectCardButton"')
        fields = edit_template.index("card-editor-edit-top")

        self.assertIn("Detect Card", edit_template)
        self.assertIn(
            "{% set card_name_label = 'Card Pokemon' %}",
            edit_template,
        )
        name_fields = Path("app/templates/_card_name_fields.html").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "card_name_label|default('Card name', true)",
            name_fields,
        )
        self.assertLess(form_start, button)
        self.assertLess(button, fields)
        self.assertNotIn("data-card-filename-detect-on-upload", edit_template)

    def test_parse_card_filename_matches_pokemon_and_set_metadata(self):
        self.assertEqual(
            parse_card_filename(r"C:\cards\20240101_123456_meowth_de_galar 25-110.JPG"),
            CardFilenameMetadata("Meowth de Galar", "25", "110"),
        )
        self.assertEqual(
            parse_card_filename("pikachu 4-110.png"),
            CardFilenameMetadata("Pikachu", "4", "110"),
        )
        self.assertEqual(
            parse_card_filename("mr_mime 4-110.webp"),
            CardFilenameMetadata("Mr. Mime", "4", "110"),
        )
        self.assertEqual(
            parse_card_filename("meowth_de_galar.jpg"),
            CardFilenameMetadata("Meowth de Galar"),
        )
        self.assertEqual(
            parse_card_filename("meowth 25.png"),
            CardFilenameMetadata("Meowth", "25"),
        )
        self.assertEqual(
            parse_card_filename("meowth_de_galar 25–110 (1).jpg"),
            CardFilenameMetadata("Meowth de Galar", "25", "110"),
        )
        self.assertEqual(
            parse_card_filename("bisharp 10_135 3.jpg"),
            CardFilenameMetadata("Bisharp", "10", "135", "3"),
        )
        self.assertEqual(
            parse_card_filename("bisharp 10_135 3"),
            CardFilenameMetadata("Bisharp", "10", "135", "3"),
        )
        self.assertEqual(
            parse_card_filename("bisharp 10_135 3.jpg").value,
            "3",
        )
        self.assertEqual(
            parse_card_filename("bisharp 10_135.jpg"),
            CardFilenameMetadata("Bisharp", "10", "135"),
        )
        self.assertEqual(
            parse_card_filename("meowth_de_galar 25_110 3,5.png"),
            CardFilenameMetadata("Meowth de Galar", "25", "110", "3.5"),
        )
        self.assertEqual(
            parse_card_filename("mr_mime 4_110 2.5.webp"),
            CardFilenameMetadata("Mr. Mime", "4", "110", "2.5"),
        )
        self.assertEqual(
            parse_card_filename("bisharp 10_135 3 (1).jpg"),
            CardFilenameMetadata("Bisharp", "10", "135", "3"),
        )
        self.assertEqual(
            parse_card_filename("bisharp 10_135 3.50"),
            CardFilenameMetadata("Bisharp", "10", "135", "3.50"),
        )
        self.assertIsNone(parse_card_filename("img_1234.jpg"))
        self.assertEqual(card_name_from_filename("Pikachu V.txt"), "Pikachu V")

    def test_set_total_field_is_editable(self):
        rendered = main.templates.get_template("_card_set_fields.html").render(
            card_conditions=[],
            card_artists=[],
            card_languages=[],
            card_language_flags={},
            card_language_flag_emojis={},
            card_language_codes=set(),
        )
        tag = re.search(r'<input[^>]*id="total-number"[^>]*>', rendered, re.DOTALL)

        self.assertIsNotNone(tag)
        self.assertNotIn("readonly", tag.group(0))
        self.assertIn('name="total_number"', tag.group(0))

    async def test_create_card_saves_detected_set_total(self):
        db = SimpleNamespace(add=Mock(), commit=AsyncMock())
        with (
            patch.object(
                main,
                "get_or_create_card_set",
                new=AsyncMock(return_value=None),
            ) as get_card_set,
            patch.object(
                main,
                "pokemon_for_card_name",
                new=AsyncMock(return_value=[]),
            ),
        ):
            response = await main.create_card(
                request=SimpleNamespace(),
                name="Meowth",
                card_type="pokemon",
                number_in_set="25",
                total_number="110",
                quantity=1,
                value=0,
                picture=None,
                db=db,
                current_user=SimpleNamespace(id=3),
            )

        self.assertEqual(get_card_set.await_args.kwargs["total_number"], 110)
        card = db.add.call_args.args[0]
        self.assertEqual(card.name, "Meowth")
        self.assertEqual(card.number, "25")
        self.assertEqual(response.status_code, 303)

    async def test_edit_card_saves_detected_set_total(self):
        card = SimpleNamespace(
            id=12,
            owner_id=7,
            card_type="pokemon",
            name="Meowth",
            quantity=1,
            value=0.0,
            groups=[],
            card_set=None,
            extra_data=None,
            card_owner_id=None,
            energy_types=None,
            hp=None,
            level=None,
            stage=None,
            evolves_from=None,
            evolves_to=None,
            pokemons_in_art=[],
            back_img=None,
            updated_at=None,
            created_at=None,
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: card
                )
            ),
            commit=AsyncMock(),
        )
        with (
            patch.object(
                main,
                "get_or_create_card_set",
                new=AsyncMock(return_value=None),
            ) as get_card_set,
            patch.object(
                main,
                "pokemon_for_card_name",
                new=AsyncMock(return_value=[]),
            ),
        ):
            response = await main.edit_card(
                request=SimpleNamespace(headers={}),
                card_id=12,
                name="Meowth",
                card_type="pokemon",
                number_in_set="25",
                total_number="110",
                quantity=1,
                value=0,
                picture=None,
                back_picture=None,
                db=db,
                current_user=SimpleNamespace(id=7),
            )

        self.assertEqual(get_card_set.await_args.kwargs["total_number"], 110)
        self.assertEqual(card.number, "25")
        self.assertEqual(response.status_code, 303)

    async def test_add_cards_from_images_uses_detected_card_fields(self):
        picture = UploadFile(
            file=BytesIO(b"\x89PNG\r\n\x1a\npayload"),
            filename="bisharp 10_135 3.png",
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
                with (
                    patch.object(
                        main,
                        "get_owned_card_group",
                        new=AsyncMock(return_value=None),
                    ),
                    patch.object(
                        main,
                        "pokemon_for_card_name",
                        new=AsyncMock(return_value=[]),
                    ) as pokemon_for_name,
                    patch.object(
                        main,
                        "calculate_color_value",
                        return_value=[[0, 0, 0]],
                    ),
                ):
                    response = await main.add_cards_from_images(
                        pictures=[picture],
                        group_id=None,
                        db=db,
                        current_user=SimpleNamespace(id="owner-uuid"),
                    )
            finally:
                os.chdir(original_directory)

        card = db.add.call_args.args[0]
        self.assertEqual(card.name, "Bisharp")
        self.assertEqual(card.number, "10")
        self.assertEqual(card.value, 3.0)
        self.assertEqual(pokemon_for_name.await_args.args[1], "Bisharp")
        self.assertIn("bulk_added=1", response.headers["location"])

    async def test_save_cropped_cards_uses_detected_card_fields(self):
        picture = UploadFile(
            file=BytesIO(b"\xff\xd8\xffjpeg"),
            filename="bisharp 10_135 3.jpg",
            headers=Headers({"content-type": "image/jpeg"}),
        )
        db = SimpleNamespace(
            add_all=Mock(),
            commit=AsyncMock(),
            rollback=AsyncMock(),
        )
        original_directory = os.getcwd()

        with tempfile.TemporaryDirectory() as temporary_directory:
            try:
                os.chdir(temporary_directory)
                with (
                    patch.object(
                        main,
                        "get_owned_card_group",
                        new=AsyncMock(return_value=None),
                    ),
                    patch.object(
                        main,
                        "pokemon_for_card_name",
                        new=AsyncMock(return_value=[]),
                    ) as pokemon_for_name,
                    patch.object(
                        main,
                        "calculate_color_value",
                        return_value=[[0, 0, 0]],
                    ),
                ):
                    result = await main.save_cropped_cards(
                        names=["bisharp 10_135 3"],
                        pictures=[picture],
                        group_id=None,
                        db=db,
                        current_user=SimpleNamespace(id="owner-uuid"),
                    )
            finally:
                os.chdir(original_directory)

        cards = db.add_all.call_args.args[0]
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0].name, "Bisharp")
        self.assertEqual(cards[0].number, "10")
        self.assertEqual(cards[0].value, 3.0)
        self.assertEqual(pokemon_for_name.await_args.args[1], "Bisharp")
        self.assertEqual(result["cards"][0]["name"], "Bisharp")


if __name__ == "__main__":
    unittest.main()
