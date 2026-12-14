import unittest

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.database import Base
from app.main import seed_pokemon_catalog
from app.pokedex import POKEDEX_BY_ID


class PokedexTests(unittest.IsolatedAsyncioTestCase):
    def test_base_covers_the_supplied_national_pokedex_range(self):
        self.assertEqual(len(POKEDEX_BY_ID), 1025)
        self.assertEqual(POKEDEX_BY_ID[1], "Bulbasaur")
        self.assertEqual(POKEDEX_BY_ID[1025], "Pecharunt")

    def test_catalog_includes_expected_names_at_known_ids(self):
        self.assertEqual(POKEDEX_BY_ID[25], "Pikachu")
        self.assertEqual(POKEDEX_BY_ID[669], "Flabébé")
        self.assertEqual(POKEDEX_BY_ID[1025], "Pecharunt")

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
                        "FROM pokemons"
                    )
                )
                count, pikachu = result.one()
            self.assertEqual(count, 1025)
            self.assertEqual(pikachu, "Pikachu")
        finally:
            await engine.dispose()


if __name__ == "__main__":
    unittest.main()
