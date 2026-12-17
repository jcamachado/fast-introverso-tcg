import unittest
from pathlib import Path
from types import SimpleNamespace

from app import main


def render_card_detail(
    holo_type=None,
    origin_region="Kanto (Generation 1)",
    card_type="pokemon",
):
    fields = (
        "id name display_name condition quantity card_type language artist "
        "release_year stamp holo_type energy_types energy_type color body_text "
        "extra_name_text flavor_text card_owner_id color_value rarity hp level "
        "stage evolves_from evolves_to is_ex is_big_ex is_mega is_v is_vmax "
        "is_vstar is_delta_species is_team_rocket is_shiny is_radiant is_dark "
        "is_light is_acespec is_supporter is_tool is_stadium is_fossil is_special "
        "energies_provided holo_pattern picture_path value"
    ).split()
    card = SimpleNamespace(**{field: None for field in fields})
    card.id = 12
    card.name = "Charizard"
    card.display_name = "Charizard ex"
    card.condition = "Near Mint, NM"
    card.quantity = 2
    card.card_type = card_type
    card.language = "en"
    card.number = "006"
    card.value = 25.0
    card.artist = "Mitsuhiro Arita"
    card.holo_type = holo_type
    card.picture_path = "uploads/charizard.jpg"
    card.energy_types = ["Fire"]
    card.pokemons_in_art = []
    card.groups = [
        SimpleNamespace(id=4, name="Trade Binder", color="#B91C1C"),
        SimpleNamespace(id=9, name="Favorites", color="#0369A1"),
    ]
    card.is_ex = True
    card.card_set = SimpleNamespace(
        name="Base Set",
        code="base1",
        display_card_total=102,
        release_year=1999,
    )
    return main.templates.get_template("card_detail.html").render(
        request=None,
        user=SimpleNamespace(
            can_admin=False,
            profile_image_path=None,
            display_name=None,
            username="collector",
        ),
        card=card,
        has_image=True,
        pokemon_energy_types=main.POKEMON_ENERGY_TYPES,
        group_color_text=main.CARD_GROUP_TEXT_COLORS,
        origin_region=origin_region,
    )


class CardDetailLayoutTests(unittest.TestCase):
    def test_key_card_data_is_grouped_in_the_left_column(self):
        rendered = render_card_detail()

        self.assertIn('class="col-md-7 order-2 order-md-1"', rendered)
        self.assertIn('aria-label="Important card information"', rendered)
        for label in (
            "Display name",
            "Artist",
            "Condition",
            "Quantity",
            "Set",
            "Number",
            "Price",
            "Language",
        ):
            with self.subTest(label=label):
                self.assertIn(f"<dt>{label}</dt>", rendered)
        self.assertIn("Charizard ex", rendered)
        self.assertIn("Mitsuhiro Arita", rendered)
        self.assertIn("Near Mint, NM", rendered)
        self.assertIn("006/102", rendered)

    def test_holo_type_is_only_displayed_for_holo_cards(self):
        non_holo = render_card_detail()
        holo = render_card_detail(holo_type="Foil")

        self.assertNotIn("<dt>Holo type</dt>", non_holo)
        self.assertIn("<dt>Holo type</dt>", holo)
        self.assertIn("<dd>Foil</dd>", holo)

    def test_origin_region_is_shown_only_for_pokemon_cards(self):
        pokemon_view = render_card_detail(origin_region="Alola (Generation 7)")
        trainer_view = render_card_detail(card_type="trainer")

        self.assertIn("<dt>Origin region</dt>", pokemon_view)
        self.assertIn("<dd>Alola (Generation 7)</dd>", pokemon_view)
        self.assertNotIn("<dt>Origin region</dt>", trainer_view)

    def test_card_image_is_in_the_right_column(self):
        rendered = render_card_detail()
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")

        self.assertIn('class="col-md-5 order-1 order-md-2"', rendered)
        self.assertIn('class="card-detail-image"', rendered)
        self.assertIn('src="/static/uploads/charizard.jpg"', rendered)
        self.assertIn(".card-detail-image", styles)
        self.assertIn("#cardEditorModal .card-detail-image", styles)
        self.assertIn("max-height: calc(100dvh - 14rem)", styles)

    def test_card_detail_is_read_only_and_shows_all_groups(self):
        rendered = render_card_detail()

        self.assertIn("Trade Binder", rendered)
        self.assertIn("Favorites", rendered)
        self.assertNotIn('href="/cards/edit/12"', rendered)
        self.assertNotIn('href="/cards/crop_card?card_id=12"', rendered)


if __name__ == "__main__":
    unittest.main()
