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
        origin_region_name="Kanto",
        group_id=None,
        has_image=True,
        picture_path="uploads/charizard.jpg",
        group=None,
    )
    for field, value in overrides.items():
        setattr(card, field, value)
    if "image_items" not in overrides:
        card.image_items = (
            [{
                "label": "Front",
                "kind": "front",
                "path": card.picture_path,
                "src": f"/static/{card.picture_path}",
            }]
            if card.has_image and card.picture_path
            else []
        )
    return card


def render_listing(cards, groups=None):
    return main.templates.get_template("cards.html").render(
        cards=cards,
        groups=groups or [],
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
        pokemon_region_options=main.POKEMON_REGION_FILTER_OPTIONS,
    )


class CardListingLayoutTests(unittest.TestCase):
    def test_pokemon_energy_icons_sit_beside_the_type_tag(self):
        rendered = render_listing([make_card()])

        card_type_start = rendered.index('data-card-type="pokemon"')
        top_actions_start = rendered.index('class="card-top-actions"', card_type_start)
        top_actions = rendered[top_actions_start:rendered.index("</div>", top_actions_start)]
        heading_start = rendered.index('class="card-heading-row"', top_actions_start)
        heading = rendered[heading_start:rendered.index('class="card-set-number-row"', heading_start)]

        self.assertIn("Pokémon", top_actions)
        self.assertIn("data-card-type-badge", top_actions)
        self.assertIn("data-card-energy-types", top_actions)
        self.assertIn("/static/template-imgs/energy-imgs/25px/fire.png", top_actions)
        self.assertNotIn("data-card-type-badge", heading)
        self.assertNotIn("data-card-energy-types", heading)
        self.assertNotIn("data-card-energy-row", rendered)
        self.assertNotIn("<strong>Energy:</strong>", rendered)

    def test_energy_card_rainbow_icons_sit_beside_the_type_tag(self):
        rendered = render_listing(
            [make_card(card_type="energy", energy_types=["Rainbow"])]
        )

        card_type_start = rendered.index('data-card-type="energy"')
        top_actions_start = rendered.index('class="card-top-actions"', card_type_start)
        top_actions = rendered[top_actions_start:rendered.index("</div>", top_actions_start)]
        self.assertIn("Energy", top_actions)
        self.assertIn("rainbow1.png", top_actions)
        self.assertIn("rainbow2.png", top_actions)

    def test_group_names_are_not_shown_as_card_listing_badges(self):
        rendered = render_listing([make_card()])

        self.assertNotIn('class="badge rounded-pill card-group-badge"', rendered)

    def test_listing_language_badge_shows_only_a_supported_icon(self):
        rendered = render_listing([make_card(language="en")])
        language_tag = rendered[
            rendered.index('data-card-language-tag'):
            rendered.index("</div>", rendered.index('data-card-language-tag'))
        ]

        self.assertIn("/static/template-imgs/flags/en-us.png", language_tag)
        self.assertNotIn("data-language-label", rendered)
        self.assertNotIn(">en</span>", rendered)

    def test_listing_hides_language_badge_when_no_icon_is_available(self):
        rendered = render_listing([make_card(language="unknown")])
        language_tag_start = rendered.index('data-card-language-tag')
        language_tag = rendered[
            rendered.rfind("<span", 0, language_tag_start):
            rendered.index("</span>", language_tag_start) + len("</span>")
        ]

        self.assertIn("hidden", language_tag)
        self.assertNotIn("unknown", language_tag)

    def test_price_and_pokemon_region_filters_are_available(self):
        rendered = render_listing([
            make_card(card_type="pokemon", origin_region_name="Kanto")
        ])

        self.assertIn('id="priceFilterOperator"', rendered)
        for operator in ("=", ">", "<"):
            self.assertIn(f'<option value="{operator}">', rendered)
        self.assertIn('id="priceFilterValue"', rendered)
        self.assertIn('id="pokemonRegionFilter"', rendered)
        self.assertIn('<option value="Hisui">Hisui</option>', rendered)
        self.assertIn('data-card-region="Kanto"', rendered)

    def test_sort_by_pokedex_number_is_available(self):
        rendered = render_listing([make_card()])

        self.assertIn('<option value="pokedex"', rendered)
        self.assertIn("Pokédex number", rendered)

        script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn('sortBy === "pokedex"', script)
        self.assertIn("cardPokedexId", script)

    def test_filter_logic_uses_price_operator_and_pokemon_region(self):
        script = Path("static/cards.js").read_text(encoding="utf-8")

        self.assertIn(
            'priceFilterOperator.addEventListener("change", applyCardTypeFilter)',
            script,
        )
        self.assertIn(
            'priceFilterValue.addEventListener("input", applyCardTypeFilter)',
            script,
        )
        self.assertIn(
            'pokemonRegionFilter.addEventListener("change", applyCardTypeFilter)',
            script,
        )
        self.assertIn('card.dataset.cardType === "pokemon"', script)
        self.assertIn('card.dataset.cardRegion === selectedRegion', script)
        self.assertIn("function saveCardListFilters()", script)
        self.assertIn("function restoreCardListFilters()", script)
        self.assertIn('sessionStorage.setItem("cardListFilters"', script)
        self.assertIn('sessionStorage.removeItem("cardListFilters")', script)
        self.assertIn("restoreCardListFilters();", script)
        self.assertIn(
            'document.getElementById("cardSortBy")?.form?.addEventListener(',
            script,
        )

    def test_name_search_is_available_and_combines_with_existing_filters(self):
        rendered = render_listing([make_card()])
        script = Path("static/cards.js").read_text(encoding="utf-8")

        self.assertIn('id="cardNameSearch"', rendered)
        self.assertIn("Search cards by name", rendered)
        self.assertIn(
            'cardNameSearch.addEventListener("input", applyCardTypeFilter)',
            script,
        )
        self.assertIn(
            "searchableName.includes(nameQuery)",
            script,
        )
        self.assertIn("|| !matchesName", script)

    def test_hide_zero_quantity_filter_is_available(self):
        rendered = render_listing([
            make_card(quantity=0),
            make_card(id=2, quantity=3),
        ])

        self.assertIn('id="hideZeroQuantityFilter"', rendered)
        self.assertIn("Hide cards with quantity 0", rendered)
        self.assertIn('data-card-quantity="0"', rendered)
        checkbox = re.search(r'<input[^>]*id="hideZeroQuantityFilter"[^>]*>', rendered)
        self.assertIsNotNone(checkbox)
        self.assertNotIn("checked", checkbox.group(0))

        script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn(
            'hideZeroQuantityFilter.addEventListener("change", applyCardTypeFilter)',
            script,
        )
        self.assertIn("const hideZeroQuantity = hideZeroQuantityFilter.checked;", script)
        self.assertIn("const matchesQuantity = !hideZeroQuantity || quantity > 0;", script)
        self.assertIn("|| !matchesQuantity;", script)

    def test_card_number_is_visible_after_the_card_name(self):
        rendered = render_listing([make_card()])

        heading_start = rendered.index('class="card-heading-row"')
        heading_end = rendered.index('class="card-set-number-row"', heading_start)
        heading = rendered[heading_start:heading_end]
        self.assertIn('data-card-name-edit', heading)
        self.assertIn('data-card-display-number', heading)
        self.assertIn(">004/102</span>", heading)
        self.assertLess(
            heading.index('data-card-name-edit'),
            heading.index('data-card-display-number'),
        )
        self.assertIn('data-card-field="collection"', rendered)
        self.assertNotIn('data-card-field="number"', rendered)
        script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn('querySelector("[data-card-display-number]")', script)
        self.assertIn("formatCardSetNumber(\n            updatedCard.number", script)

    def test_quantity_and_value_share_a_row(self):
        rendered = render_listing([make_card()])

        row = rendered[rendered.index('class="card-quantity-value-row"'):]
        row = row[: row.index("cardEditorModal")]
        self.assertEqual(row.count('class="card-quantity-value-group'), 2)
        self.assertIn("gap: 0.25rem 0.4rem", rendered)
        self.assertIn("Quantity:", row)
        self.assertIn("data-card-quantity", row)
        self.assertNotIn("Value</label>", row)
        self.assertIn("data-card-value", row)
        self.assertIn('placeholder="Price"', row)
        self.assertIn('data-card-language-tag', row)
        self.assertLess(row.index("Quantity:"), row.index("placeholder=\"Price\""))

    def test_empty_price_uses_price_placeholder(self):
        rendered = render_listing([make_card(value=0.0)])
        value_input = re.search(
            r'<input[^>]*data-card-value[^>]*>',
            rendered,
        )

        self.assertIsNotNone(value_input)
        self.assertIn('value=""', value_input.group(0))
        self.assertIn('placeholder="Price"', value_input.group(0))
        self.assertIn(".card-value-input::placeholder", rendered)
        inline_script = Path("static/card-inline-edit.js").read_text(
            encoding="utf-8"
        )
        self.assertIn('parsed === 0 ? "" : formatCardValue(parsed)', inline_script)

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

        self.assertNotIn(">Value</label>", rendered)
        self.assertIn("<span>R$</span>", rendered)
        self.assertIn('placeholder="Price"', rendered)
        self.assertIn('data-card-language-tag', rendered)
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

        controls_start = rendered.index(
            'class="card-quantity-value-group card-price-group"'
        )
        controls_end = rendered.index(
            'data-value-status',
            controls_start,
        )
        controls_end = rendered.index("</div>", controls_end)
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

    def test_listed_card_name_uses_display_name(self):
        rendered = render_listing([
            make_card(name="Bisharp", display_name="Bisharp Display Name")
        ])
        name_input = re.search(r"<input[^>]*data-card-name-edit[^>]*>", rendered)

        self.assertIsNotNone(name_input)
        self.assertIn('value="Bisharp Display Name"', name_input.group(0))
        script = Path("static/cards.js").read_text(encoding="utf-8")
        inline_script = Path("static/card-inline-edit.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("if (nameInput) nameInput.value = displayName;", script)
        self.assertIn("display_name: name", inline_script)

    def test_client_grid_uses_card_image_not_energy_icon(self):
        rendered = render_listing([make_card()])

        energy_icon = rendered.index(
            "/static/template-imgs/energy-imgs/25px/fire.png"
        )
        placeholder = rendered.index('data-card-placeholder')
        self.assertLess(energy_icon, placeholder)
        self.assertNotIn("uploads/charizard.jpg", rendered)
        script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn('const frontImage = imageItems.find((item) => item?.slot === "front")', script)
        self.assertIn("cardElement.dataset.gridImage = frontImage.src", script)

    def test_bulk_edit_modal_can_add_selected_cards_to_a_group(self):
        rendered = render_listing(
            [make_card()],
            groups=[
                SimpleNamespace(
                    id=7,
                    name="Favorites",
                    color="#475569",
                    description="",
                )
            ],
        )

        self.assertIn('id="bulkEditGroup"', rendered)
        self.assertIn("Add to group", rendered)
        self.assertIn('<option value="7">Favorites</option>', rendered)

        script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn('document.getElementById("bulkEditGroup")', script)
        self.assertIn("payload.group_id = Number(groupId)", script)
        self.assertIn("card.dataset.cardGroupId = String(result.group_id)", script)

    def test_card_creation_actions_are_only_on_my_cards_page(self):
        navbar = Path("app/templates/base.html").read_text(encoding="utf-8")
        home = Path("app/templates/home.html").read_text(encoding="utf-8")
        cards = Path("app/templates/cards.html").read_text(encoding="utf-8")

        self.assertNotIn('href="/cards/create"', navbar)
        self.assertNotIn('href="/cards/add-images"', navbar)
        self.assertNotIn('href="/cards/create"', home)
        self.assertIn('href="/cards/create{% if selected_group %}', cards)
        self.assertIn('href="/cards/add-images{% if selected_group %}', cards)

    def test_listing_has_eye_action_for_modal_card_details(self):
        rendered = render_listing([make_card()])

        self.assertIn('data-card-view', rendered)
        self.assertIn('class="bi bi-eye"', rendered)
        self.assertIn('title="View Charizard"', rendered)

    def test_set_artwork_is_shown_in_the_listing_when_available(self):
        rendered = render_listing([
            make_card(card_set=SimpleNamespace(
                name="POP Series 2",
                display_card_total=17,
            ))
        ])

        self.assertIn(
            'data-card-set-logo="/static/template-imgs/set_img/POP%20Series%202.webp"',
            rendered,
        )
        self.assertIn(
            'src="/static/template-imgs/set_img/POP%20Series%202.webp"',
            rendered,
        )
        self.assertIn(
            'src="/static/template-imgs/set_img/POP%20Series%202%20-%20icon.webp"',
            rendered,
        )
        self.assertIn("flex: 0 0 3.75rem", rendered)
        self.assertIn('data-card-field="collection"]', rendered)
        self.assertIn("text-overflow: ellipsis", rendered)
        script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn("updatedCard.set_image_urls", script)
        self.assertIn("data-card-set-artwork-inline", script)

    def test_client_grid_loads_and_draws_the_selected_set_logo(self):
        script = Path("static/cards.js").read_text(encoding="utf-8")
        effects = Path("static/grid_effects.js").read_text(encoding="utf-8")

        self.assertIn(
            "setLogoSource: element.dataset.cardSetLogo || element.dataset.cardSetIcon",
            script,
        )
        self.assertIn("const setLogoSources = [...new Set(", script)
        self.assertIn("setLogo: card.setLogo", script)
        self.assertIn("if (card.setLogo)", effects)
        self.assertIn("context.drawImage(card.setLogo", effects)
        self.assertIn("plaqueHeight - setLogoHeight", effects)
        self.assertNotIn("energyIconGroups", effects)
        self.assertNotIn("energyIcons: card.energyTypes.map", script)

    def test_client_grid_includes_display_name_full_price_and_holo_pattern(self):
        script = Path("static/cards.js").read_text(encoding="utf-8")
        effects = Path("static/grid_effects.js").read_text(encoding="utf-8")

        self.assertIn("displayName: element.dataset.cardName", script)
        self.assertIn('data-card-holo-pattern="{{ card.holo_pattern or \'\' }}"', Path(
            "app/templates/cards.html"
        ).read_text(encoding="utf-8"))
        self.assertIn('new Intl.NumberFormat("pt-BR"', effects)
        self.assertIn("card.displayName || card.name || \"N/A\"", effects)
        self.assertIn("const holoDetails = [card.holoType, card.holoPattern]", effects)
        self.assertIn("detail.kind === \"name\"", effects)
        self.assertIn("detail.text", effects)

    def test_multiple_card_images_render_with_browse_controls(self):
        rendered = render_listing([make_card()])
        script = Path("static/card_image_browser.js").read_text(encoding="utf-8")
        cards_script = Path("static/cards.js").read_text(encoding="utf-8")

        self.assertIn('data-card-placeholder', rendered)
        self.assertNotIn('data-card-image-browser', rendered)
        self.assertIn("function initializeCardImageBrowsers", script)
        self.assertIn("card-image-browser-thumbnail", script)
        self.assertIn("pointerdown", script)
        self.assertIn("ArrowLeft", script)
        self.assertIn("ArrowRight", script)
        self.assertIn('fetch("/api/cards/images"', cards_script)
        self.assertIn("window.initializeCardImageBrowsers?.(browser)", cards_script)

    def test_listing_images_and_scripts_are_loaded_progressively(self):
        cards = [make_card(id=index) for index in range(1, 6)]
        rendered = render_listing(cards)
        cards_script = Path("static/cards.js").read_text(encoding="utf-8")

        self.assertEqual(rendered.count('data-card-placeholder'), 5)
        self.assertNotIn('data-card-image-browser', rendered)
        self.assertIn("const CARD_IMAGE_BATCH_SIZE = 25", cards_script)
        self.assertIn("Math.floor(position / CARD_IMAGE_BATCH_SIZE)", cards_script)
        self.assertIn('rootMargin: "400px 0px"', cards_script)
        self.assertIn("cards.forEach((card) => observer.observe(card))", cards_script)
        self.assertIn('image.loading = Number(cardElement.dataset.cardPosition) < 4', cards_script)
        self.assertIn('image.fetchPriority = Number(cardElement.dataset.cardPosition) < 4', cards_script)
        self.assertIn('<script src="/static/cards.js?v=19" defer></script>', rendered)
        self.assertIn('<script src="/static/card-inline-edit.js?v=3" defer></script>', rendered)
        self.assertNotIn('<script src="/static/grid_effects.js"', rendered)
        self.assertNotIn('<script src="/static/card_editor.js"', rendered)

    def test_listing_filters_initialize_before_nonblocking_image_batches(self):
        script = Path("static/cards.js").read_text(encoding="utf-8")
        filter_initialization = script.rindex("applyCardTypeFilter();")
        image_loading = script.rindex("void loadCardImagesInBatches();")

        self.assertLess(filter_initialization, image_loading)
        self.assertNotIn("await loadCardImagesInBatches()", script)

    def test_grid_control_uses_custom_text_instead_of_group_description(self):
        rendered = render_listing([make_card()])

        self.assertIn('id="shareGridButton"', rendered)
        self.assertIn(">Share</span>", rendered)
        self.assertNotIn('id="downloadGridButton"', rendered)
        self.assertNotIn('id="shareBtn"', rendered)
        self.assertNotIn("Share selected", rendered)
        self.assertIn('id="gridDescriptionModal"', rendered)
        self.assertIn('id="gridDescriptionForm"', rendered)
        self.assertIn('id="gridDescriptionInput"', rendered)
        self.assertIn('placeholder="Optional text for the grid header"', rendered)
        self.assertIn('id="gridStyleSelect"', rendered)
        self.assertIn('<option value="sandy_group" selected>Sandy Group</option>', rendered)
        self.assertIn('<option value="dotamengo">Dotamengo</option>', rendered)
        self.assertIn('id="confirmShareGridButton"', rendered)
        self.assertIn("Share card grid", rendered)
        self.assertNotIn("Create grid", rendered)
        self.assertNotIn("Create card grid", rendered)
        self.assertNotIn("bi-grid-3x3 me-1", rendered)
        self.assertNotIn("data-grid-description", rendered)
        script = Path("static/cards.js").read_text(encoding="utf-8")
        effects = Path("static/grid_effects.js").read_text(encoding="utf-8")
        self.assertIn("grid_style: gridStyleSelect.value", script)
        self.assertIn("gridStyleSelect.value", script)
        self.assertIn("resolveCardGridStyle(", effects)
        self.assertIn("drawGridStyleCracks(", effects)

    def test_read_only_card_modal_has_a_share_action_in_sticky_header(self):
        rendered = render_listing([make_card()])

        self.assertIn('id="cardViewShareButton"', rendered)
        self.assertIn('aria-label="Share this card as a grid"', rendered)
        self.assertIn("#cardEditorModal .modal-header", rendered)
        self.assertIn("position: sticky", rendered)
        script = Path("static/cards.js").read_text(encoding="utf-8")
        self.assertIn("gridCardSelectionOverride = [cardId]", script)
        self.assertIn("showGridModalAfterViewClose", script)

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
