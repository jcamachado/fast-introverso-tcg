import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from app import main


def make_card(**overrides):
    card = SimpleNamespace(
        id=1,
        card_type="pokemon",
        display_name="Charizard",
        name="Charizard",
        language="en",
        holo_type="Holo",
        energy_types=["Fire"],
        card_set=SimpleNamespace(name="Base Set", display_card_total=102),
        number="004",
        quantity=2,
        value=12.5,
        condition="Near Mint",
        group_id=None,
        has_image=True,
        picture_path="uploads/charizard.jpg",
        group=None,
    )
    for field, value in overrides.items():
        setattr(card, field, value)
    return card


def render_listing(cards):
    return main.templates.get_template("cards.html").render(
        cards=cards,
        groups=[],
        group_colors=main.CARD_GROUP_COLORS,
        group_color_text=main.CARD_GROUP_TEXT_COLORS,
        selected_group=None,
        show_ungrouped=False,
        sort_by="name",
        sort_order="asc",
        group_created=False,
        group_updated=False,
        group_error=None,
        edit_group=False,
        group_edit_error=None,
        bulk_added=0,
        bulk_ignored=0,
        bulk_error=None,
        user=SimpleNamespace(
            can_admin=False,
            display_name="Tester",
            username="tester",
            profile_image_path=None,
        ),
        card_types=main.CARD_TYPES,
        card_conditions=main.CARD_CONDITIONS,
        pokemon_energy_types=main.POKEMON_ENERGY_TYPES,
        card_language_flags=main.CARD_LANGUAGE_FLAGS,
        card_language_flag_emojis=main.CARD_LANGUAGE_FLAG_EMOJIS,
    )


class CardListingLayoutTests(unittest.TestCase):
    def test_pokemon_energy_icons_sit_beside_the_type_tag(self):
        rendered = render_listing([make_card()])

        heading = rendered[rendered.index("data-card-type-badge"):]
        heading = heading[: heading.index('class="card-set-number-row"')]
        self.assertIn("Pokémon", heading)
        self.assertIn("data-card-energy-types", heading)
        self.assertIn("/static/template-imgs/energy-imgs/25px/fire.png", heading)
        self.assertNotIn("data-card-energy-type-names", heading)
        self.assertNotIn("data-card-energy-row", rendered)
        self.assertNotIn("<strong>Energy:</strong>", rendered)

    def test_energy_card_rainbow_icons_sit_beside_the_type_tag(self):
        rendered = render_listing(
            [make_card(card_type="energy", energy_types=["Rainbow"])]
        )

        heading = rendered[rendered.index("data-card-type-badge"):]
        heading = heading[: heading.index('class="card-set-number-row"')]
        self.assertIn("Energy", heading)
        self.assertIn("rainbow1.png", heading)
        self.assertIn("rainbow2.png", heading)
        self.assertNotIn("data-card-energy-type-names", heading)

    def test_set_and_number_share_a_row(self):
        rendered = render_listing([make_card()])

        row = rendered[rendered.index('class="card-set-number-row"'):]
        row = row[: row.index('class="card-quantity-value-row"')]
        self.assertIn('data-card-field="collection"', row)
        self.assertIn("Base Set", row)
        self.assertIn('data-card-field="number"', row)
        self.assertIn("004/102", row)

    def test_quantity_and_value_share_a_row(self):
        rendered = render_listing([make_card()])

        row = rendered[rendered.index('class="card-quantity-value-row"'):]
        row = row[: row.index("cardEditorModal")]
        self.assertEqual(row.count('class="card-quantity-value-group"'), 2)
        self.assertIn("gap: 0.25rem 0.4rem", rendered)
        self.assertIn("Quantity:", row)
        self.assertIn("data-card-quantity", row)
        self.assertIn("Value</label>", row)
        self.assertIn("data-card-value", row)
        self.assertLess(row.index("Quantity:"), row.index("Value</label>"))

    def test_listing_card_image_height_is_reduced(self):
        rendered = render_listing([make_card()])

        self.assertIn("height: 210px", rendered)
        self.assertNotIn("height: 240px", rendered)

    def test_quantity_uses_circular_plus_minus_buttons(self):
        rendered = render_listing([make_card()])

        self.assertIn('data-quantity-step="1"', rendered)
        self.assertIn('aria-label="Increase quantity">+</button>', rendered)
        self.assertIn('data-quantity-step="-1"', rendered)
        self.assertIn('aria-label="Decrease quantity">−</button>', rendered)
        self.assertIn("card-quantity-step-btn", rendered)
        self.assertIn("border-radius: 50%", rendered)
        self.assertNotIn("bi-chevron-up", rendered)
        self.assertNotIn("bi-chevron-down", rendered)
        self.assertNotIn("card-quantity-arrow", rendered)

    def test_value_box_is_compact(self):
        rendered = render_listing([make_card()])

        self.assertIn("max-width: 5rem", rendered)
        self.assertNotIn("max-width: 3.25rem", rendered)
        self.assertNotIn("max-width: 6.5rem", rendered)
        self.assertNotIn("max-width: 9rem", rendered)

    def test_value_currency_is_not_repeated_in_the_label(self):
        rendered = render_listing([make_card()])

        self.assertIn(">Value</label>", rendered)
        self.assertIn("<span>R$</span>", rendered)
        self.assertNotIn("Value (R$)", rendered)

    def test_value_save_button_is_a_circular_checkmark(self):
        rendered = render_listing([make_card()])

        self.assertIn("card-value-confirm-btn", rendered)
        self.assertIn("bi-check-lg", rendered)
        self.assertIn('aria-label="Save value"', rendered)
        self.assertIn("border-radius: 50%", rendered)
        self.assertNotIn(">Confirm</button>", rendered)

    def test_value_feedback_is_rendered_in_the_save_button_row(self):
        rendered = render_listing([make_card()])

        controls_start = rendered.index('class="card-value-controls"')
        controls_end = rendered.index("</div>", controls_start)
        controls = rendered[controls_start:controls_end]
        self.assertIn("data-value-save", controls)
        self.assertIn("data-value-status", controls)
        self.assertNotIn(
            'data-value-status',
            rendered[controls_end:rendered.index("cardEditorModal")],
        )

    def test_card_name_is_an_always_visible_editable_textbox(self):
        rendered = render_listing([make_card()])

        self.assertIn("data-card-name-edit", rendered)
        self.assertIn('value="Charizard"', rendered)
        self.assertIn(".card-title-edit-input:hover", rendered)
        self.assertNotIn("card-name-edit-button", rendered)
        name_input = re.search(r"<input[^>]*data-card-name-edit[^>]*>", rendered)
        self.assertIsNotNone(name_input)
        self.assertNotIn("hidden", name_input.group(0))

    def test_card_creation_actions_are_only_on_my_cards_page(self):
        navbar = Path("app/templates/base.html").read_text(encoding="utf-8")
        home = Path("app/templates/home.html").read_text(encoding="utf-8")
        cards = Path("app/templates/cards.html").read_text(encoding="utf-8")

        self.assertNotIn('href="/cards/create"', navbar)
        self.assertNotIn('href="/cards/add-images"', navbar)
        self.assertNotIn('href="/cards/create"', home)
        self.assertIn('href="/cards/create{% if selected_group %}', cards)
        self.assertIn('href="/cards/add-images{% if selected_group %}', cards)

    def test_listing_images_and_scripts_are_loaded_progressively(self):
        cards = [make_card(id=index) for index in range(1, 6)]
        rendered = render_listing(cards)
        images = re.findall(r"<img\s+[^>]*data-card-image[^>]*>", rendered, re.DOTALL)

        self.assertEqual(len(images), 5)
        self.assertIn('loading="eager"', images[0])
        self.assertIn('fetchpriority="high"', images[0])
        self.assertIn('decoding="async"', images[0])
        self.assertIn('loading="lazy"', images[4])
        self.assertIn('fetchpriority="low"', images[4])
        self.assertIn('<script src="/static/cards.js" defer></script>', rendered)
        self.assertIn('<script src="/static/card-inline-edit.js" defer></script>', rendered)
        self.assertNotIn('<script src="/static/grid_effects.js"', rendered)
        self.assertNotIn('<script src="/static/card_editor.js"', rendered)

    def test_grid_control_uses_custom_text_instead_of_group_description(self):
        rendered = render_listing([make_card()])

        self.assertIn('id="gridDescriptionModal"', rendered)
        self.assertIn('id="gridDescriptionForm"', rendered)
        self.assertIn('id="gridDescriptionInput"', rendered)
        self.assertIn('placeholder="Optional text for the grid header"', rendered)
        self.assertIn('id="confirmCreateGridButton"', rendered)
        self.assertIn(">Create grid</span>", rendered)
        self.assertNotIn("data-grid-description", rendered)

    def test_portuguese_language_helper_is_available_before_lazy_grid_code(self):
        cards_script = Path("static/cards.js").read_text(encoding="utf-8")
        grid_script = Path("static/grid_effects.js").read_text(encoding="utf-8")

        self.assertIn("function isPortugueseCardLanguage", cards_script)
        self.assertNotIn("function isPortugueseCardLanguage", grid_script)

    def test_bulk_edit_button_and_optional_condition_price_fields_render(self):
        rendered = render_listing([make_card()])

        self.assertIn('id="bulkEditCardsButton"', rendered)
        self.assertIn('data-bs-target="#bulkEditCardsModal"', rendered)
        self.assertIn('id="bulkEditCondition"', rendered)
        self.assertIn('id="bulkEditValue"', rendered)
        self.assertIn("Blank fields are left unchanged.", rendered)
        self.assertIn("Near Mint, NM", rendered)
        self.assertNotIn('id="bulkEditCondition" class="form-select" required', rendered)
        self.assertNotIn('id="bulkEditValue" class="form-control" required', rendered)


if __name__ == "__main__":
    unittest.main()
