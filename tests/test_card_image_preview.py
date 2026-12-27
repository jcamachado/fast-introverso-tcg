import unittest
from pathlib import Path
from types import SimpleNamespace

from app import main


CARD_FIELDS = (
    "card_type group_id name display_name extra_name_text value quantity rarity "
    "language release_year number_in_set condition artist hp level energy_types "
    "holo_type holo_pattern stamp picture_path front_img back_img gallery "
    "card_owner_id stage evolves_from evolves_to body_text flavor_text "
    "extra_data energies_provided is_ex is_big_ex is_mega is_v is_vmax "
    "is_vstar is_delta_species is_team_rocket is_shiny is_radiant is_dark "
    "is_light is_acespec is_supporter is_tool is_stadium is_fossil is_special"
).split()


def render_edit(card):
    return main.templates.get_template("edit.html").render(
        card=card,
        groups=[],
        card_sets=[],
        user=SimpleNamespace(can_admin=False),
        card_conditions=main.CARD_CONDITIONS,
        card_languages=main.CARD_LANGUAGES,
        card_language_codes=main.CARD_LANGUAGE_CODES,
        card_language_flags=main.CARD_LANGUAGE_FLAGS,
        card_language_flag_emojis=main.CARD_LANGUAGE_FLAG_EMOJIS,
        card_types=main.CARD_TYPES,
        card_rarities=main.CARD_RARITIES,
        card_artists=main.CARD_ARTISTS,
        pokemon_energy_types=main.POKEMON_ENERGY_TYPES,
        pokemon_names=main.POKEMON_NAME_OPTIONS,
    )


def make_card(picture_path):
    card = SimpleNamespace(id=1, **{field: None for field in CARD_FIELDS})
    card.card_type = "pokemon"
    card.value = 0
    card.energy_types = []
    card.picture_path = picture_path
    card.card_set = SimpleNamespace(
        name="Twilight Masquerade",
        ptcgo_code="TWM",
        code="sv6",
        display_card_total=167,
        release_year=2024,
    )
    return card


class CardImagePreviewTests(unittest.TestCase):
    def test_loaded_image_is_clickable_preview_trigger(self):
        rendered = render_edit(make_card("uploads/card.jpg"))

        self.assertIn('src="/static/uploads/card.jpg"', rendered)
        self.assertIn("data-card-image-preview", rendered)
        self.assertIn('tabindex="0"', rendered)
        self.assertIn('role="button"', rendered)

    def test_no_preview_trigger_without_an_image(self):
        rendered = render_edit(make_card(None))

        self.assertIn("No front image yet.", rendered)
        self.assertNotIn("data-card-image-preview", rendered)
        self.assertNotIn("data-card-back-preview", rendered)

    def test_editor_script_and_styles_define_the_lightbox(self):
        script = Path("static/card_editor.js").read_text(encoding="utf-8")
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")

        self.assertIn("[data-card-image-preview]", script)
        self.assertIn("card-editor-image-lightbox", script)
        self.assertIn('"Escape"', script)
        self.assertIn(".card-editor-image-lightbox-img", styles)
        self.assertIn("max-width: calc(100vw", styles)
        self.assertIn("max-height: calc(100dvh", styles)

    def test_edit_form_has_separate_front_back_and_multi_image_gallery_fields(self):
        rendered = render_edit(make_card("uploads/card.jpg"))
        script = Path("static/card_editor.js").read_text(encoding="utf-8")
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")

        self.assertIn("Card front", rendered)
        self.assertIn("Upload front image", rendered)
        self.assertIn('id="pictureFileName"', rendered)
        self.assertIn('value="card.jpg"', rendered)
        self.assertIn("Card back", rendered)
        self.assertIn('for="backPicture"', rendered)
        self.assertIn("Upload back image", rendered)
        self.assertIn('id="backPicture"', rendered)
        self.assertIn('name="back_picture"', rendered)
        self.assertIn('id="backPictureFileName"', rendered)
        self.assertIn("Card gallery", rendered)
        self.assertIn('id="galleryPictures"', rendered)
        self.assertIn('name="gallery_pictures"', rendered)
        self.assertIn("multiple", rendered)
        self.assertIn("Uploading replaces the current gallery", rendered)
        self.assertNotIn("data-card-back-preview", rendered)
        self.assertIn("initializeImageUpload", script)
        self.assertIn("Array.from(input.files || [])", script)
        self.assertIn('.join(", ")', script)
        self.assertIn("data-card-image-upload-name", script)
        self.assertIn(".card-editor-gallery-image", styles)
        self.assertIn("width: 100%", styles)


if __name__ == "__main__":
    unittest.main()
