import unittest

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base
from app.main import pokemon_for_card_name, seed_pokemon_catalog
from app.models import Pokemon
from app.pokedex import POKEDEX_BY_ID, pokemon_ids_in_name


class PokedexTests(unittest.IsolatedAsyncioTestCase):
    def test_base_covers_the_supplied_national_pokedex_range(self):
        self.assertEqual(len(POKEDEX_BY_ID), 1025)
        self.assertEqual(POKEDEX_BY_ID[1], "Bulbasaur")
        self.assertEqual(POKEDEX_BY_ID[1025], "Pecharunt")

    def test_catalog_includes_expected_names_at_known_ids(self):
        self.assertEqual(POKEDEX_BY_ID[25], "Pikachu")
        self.assertEqual(POKEDEX_BY_ID[669], "Flabébé")
        self.assertEqual(POKEDEX_BY_ID[1025], "Pecharunt")

    def test_card_name_links_every_pokemon_whose_name_it_contains(self):
        self.assertEqual(pokemon_ids_in_name("Pikachu VMAX"), [25])
        self.assertEqual(pokemon_ids_in_name("Mewtwo"), [150])
        self.assertEqual(pokemon_ids_in_name("Mew"), [151])
        self.assertEqual(pokemon_ids_in_name("Mewtwo & Mew-GX"), [150, 151])
        self.assertEqual(pokemon_ids_in_name("flabebe"), [669])
        self.assertEqual(pokemon_ids_in_name("Farfetch'd"), [83])
        self.assertEqual(pokemon_ids_in_name("Misty's Gyarados"), [130])
        self.assertEqual(pokemon_ids_in_name("Test Card"), [])

    async def test_card_name_resolver_loads_each_matched_pokemon(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            async with session_factory() as session:
                session.add_all([
                    Pokemon(pokedex_id=150, name="Mewtwo"),
                    Pokemon(pokedex_id=151, name="Mew"),
                ])
                await session.commit()

                matched = await pokemon_for_card_name(
                    session,
                    "Mewtwo & Mew-GX",
                )

            self.assertEqual(
                [pokemon.pokedex_id for pokemon in matched],
                [150, 151],
            )
        finally:
            await engine.dispose()

    async def test_database_catalog_seed_is_complete_and_idempotent(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
                await connection.run_sync(seed_pokemon_catalog)
                await connection.run_sync(seed_pokemon_catalog)
                result = await connection.execute(
                    text(
                        "SELECT COUNT(*), "
                        "(SELECT name FROM pokemons WHERE pokedex_id = 25) "
                        ", (SELECT origin_region FROM pokemons WHERE pokedex_id = 25) "
                        ", (SELECT origin_region FROM pokemons WHERE pokedex_id = 900) "
                        ", (SELECT origin_region FROM pokemons WHERE pokedex_id = 1000) "
                        "FROM pokemons"
                    )
                )
                count, pikachu, pikachu_generation, kleavor_generation, gholdengo_generation = result.one()
            self.assertEqual(count, 1025)
            self.assertEqual(pikachu, "Pikachu")
            self.assertEqual(pikachu_generation, 1)
            self.assertEqual(kleavor_generation, 8)
            self.assertEqual(gholdengo_generation, 9)
        finally:
            await engine.dispose()


if __name__ == "__main__":
    unittest.main()
