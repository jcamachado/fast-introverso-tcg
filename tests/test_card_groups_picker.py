import unittest
from pathlib import Path
from types import SimpleNamespace

from app import main


EDIT_CARD_FIELDS = (
    "card_type group_id name display_name extra_name_text value quantity rarity "
    "language release_year number_in_set condition artist hp level energy_types "
    "holo_type holo_pattern stamp picture_path front_img back_img gallery "
    "card_owner_id stage evolves_from evolves_to body_text flavor_text "
    "extra_data energies_provided is_ex is_big_ex is_mega is_v is_vmax "
    "is_vstar is_delta_species is_team_rocket is_shiny is_radiant is_dark "
    "is_light is_acespec is_supporter is_tool is_stadium is_fossil is_special"
).split()


def render_edit_card(card, groups):
    return main.templates.get_template("edit.html").render(
        card=card,
        groups=groups,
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


def make_edit_card(memberships, group_id):
    card = SimpleNamespace(id=1, **{field: None for field in EDIT_CARD_FIELDS})
    card.card_type = "pokemon"
    card.value = 0
    card.energy_types = []
    card.groups = memberships
    card.group_id = group_id
    card.card_set = None
    return card


class CardGroupsPickerTests(unittest.TestCase):
    def test_edit_form_lists_primary_group_even_without_membership(self):
        groups = [
            SimpleNamespace(id=3, name="Trade Binder"),
            SimpleNamespace(id=8, name="Favorites"),
        ]
        rendered = render_edit_card(make_edit_card([], 3), groups)

        self.assertIn('data-card-group-tag data-group-id="3"', rendered)
        self.assertIn('name="group_ids" value="3"', rendered)
        self.assertNotIn('data-card-group-tag data-group-id="8"', rendered)

    def test_edit_form_lists_all_membership_and_primary_groups_once(self):
        groups = [
            SimpleNamespace(id=3, name="Trade Binder"),
            SimpleNamespace(id=8, name="Favorites"),
        ]
        rendered = render_edit_card(make_edit_card([groups[1]], 3), groups)

        self.assertIn('data-card-group-tag data-group-id="3"', rendered)
        self.assertIn('data-card-group-tag data-group-id="8"', rendered)
        self.assertEqual(rendered.count('name="group_ids" value="3"'), 1)
        self.assertEqual(rendered.count('name="group_ids" value="8"'), 1)

        rendered = render_edit_card(make_edit_card(groups, 3), groups)
        self.assertEqual(rendered.count('name="group_ids" value="3"'), 1)
        self.assertEqual(rendered.count('name="group_ids" value="8"'), 1)
    def test_selected_groups_render_as_removable_tags_with_hidden_ids(self):
        rendered = main.templates.get_template(
            "_card_groups_picker.html"
        ).render(
            groups=[
                SimpleNamespace(id=3, name="Trade Binder"),
                SimpleNamespace(id=8, name="Favorites"),
            ],
            selected_group_ids=[3],
        )

        self.assertIn('data-card-groups-picker', rendered)
        self.assertIn('data-card-group-tag data-group-id="3"', rendered)
        self.assertIn("Trade Binder", rendered)
        self.assertIn('name="group_ids" value="3"', rendered)
        self.assertIn('data-remove-card-group="3"', rendered)
        self.assertNotIn('name="group_ids" value="8"', rendered)
        self.assertIn('list="card-group-options"', rendered)
        self.assertIn('<option value="Favorites" data-group-id="8">', rendered)

    def test_group_picker_javascript_adds_and_removes_tags(self):
        script = Path("static/card_editor.js").read_text(encoding="utf-8")

        self.assertIn("initializeCardGroupsPicker", script)
        self.assertIn('hidden.name = "group_ids"', script)
        self.assertIn("data-remove-card-group", script)


if __name__ == "__main__":
    unittest.main()
