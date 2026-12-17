import unittest
from types import SimpleNamespace

from app.pokemon_regions import (
    GENERATION_REGION_NAMES,
    POKEDEX_GENERATION_BY_ID,
    POKEDEX_GENERATION_RANGES,
    generation_for_pokedex_id,
    origin_region_for_card,
)


class PokemonRegionTests(unittest.TestCase):
    def test_pokedex_ranges_map_to_generations_and_regions(self):
        boundaries = {
            1: (1, "Kanto"),
            151: (1, "Kanto"),
            152: (2, "Johto"),
            252: (3, "Hoenn"),
            387: (4, "Sinnoh"),
            494: (5, "Unova"),
            650: (6, "Kalos"),
            722: (7, "Alola"),
            810: (8, "Galar"),
            899: (8, "Galar"),
            906: (9, "Paldea"),
            1025: (9, "Paldea"),
        }
        for pokedex_id, (generation, region) in boundaries.items():
            with self.subTest(pokedex_id=pokedex_id):
                self.assertEqual(
                    generation_for_pokedex_id(pokedex_id),
                    generation,
                )
                self.assertEqual(GENERATION_REGION_NAMES[generation], region)

        self.assertIsNone(generation_for_pokedex_id(1026))
        self.assertIsNone(GENERATION_REGION_NAMES[10])
        self.assertEqual(POKEDEX_GENERATION_RANGES[-1], (906, 1025, 9))
        self.assertEqual(len(POKEDEX_GENERATION_BY_ID), 1025)

    def test_single_pokemon_uses_dex_generation_by_default(self):
        pokemon = SimpleNamespace(pokedex_id=150, origin_region=None)

        self.assertEqual(
            origin_region_for_card(
                card_type="pokemon",
                name="Mewtwo",
                extra_name_text=None,
                pokemons=[pokemon],
            ),
            "Kanto (Generation 1)",
        )

    def test_region_mentioned_in_card_name_overrides_dex_generation(self):
        pokemon = SimpleNamespace(pokedex_id=83, origin_region=1)

        self.assertEqual(
            origin_region_for_card(
                card_type="pokemon",
                name="Galarian Farfetch'd",
                extra_name_text="Kanto",
                pokemons=[pokemon],
            ),
            "Galar (Generation 8)",
        )

    def test_region_in_extra_name_overrides_dex_generation(self):
        pokemon = SimpleNamespace(pokedex_id=58, origin_region=1)

        self.assertEqual(
            origin_region_for_card(
                card_type="pokemon",
                name="Growlithe",
                extra_name_text="Hisuian",
                pokemons=[pokemon],
            ),
            "Hisui",
        )

    def test_multiple_pokemon_or_non_pokemon_cards_have_no_origin(self):
        pokemons = [
            SimpleNamespace(pokedex_id=150, origin_region=1),
            SimpleNamespace(pokedex_id=151, origin_region=1),
        ]

        self.assertIsNone(
            origin_region_for_card(
                card_type="pokemon",
                name="Mewtwo & Mew",
                extra_name_text="Alolan",
                pokemons=pokemons,
            )
        )
        self.assertIsNone(
            origin_region_for_card(
                card_type="trainer",
                name="Kanto Supporter",
                extra_name_text=None,
                pokemons=[],
            )
        )


if __name__ == "__main__":
    unittest.main()
