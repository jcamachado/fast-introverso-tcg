import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException
from sqlalchemy import String, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

from app import main
from app.main import CARD_LANGUAGE_FLAGS, CARD_LANGUAGE_FLAG_EMOJIS
from app.database import Base
from app.models import Card, EnergyCard, Pokemon, PokemonCard, TrainerCard, User


class CardTypeTests(unittest.IsolatedAsyncioTestCase):
    def test_language_icons_map_to_the_available_flag_assets(self):
        expected_flags = {
            "pt-br.png",
            "en-us.png",
            "jp.png",
            "fr.png",
            "de.png",
            "it.png",
        }
        self.assertEqual(
            {path.rsplit("/", 1)[-1] for path in CARD_LANGUAGE_FLAGS.values()},
            expected_flags,
        )
        self.assertEqual(set(CARD_LANGUAGE_FLAG_EMOJIS), {
            "es", "spanish", "español", "ko", "korean", "한국어",
            "zh", "chinese", "中文",
        })

    def test_pokemon_records_allow_at_most_two_types(self):
        pokemon = Pokemon(pokedex_id=25, name="Pikachu", types=["Electric"])
        self.assertEqual(pokemon.types, ["Electric"])
        with self.assertRaisesRegex(ValueError, "at most two"):
            Pokemon(
                pokedex_id=25,
                name="Pikachu",
                types=["Electric", "Fire", "Water"],
            )

    def test_card_rarity_is_stored_as_text(self):
        self.assertIsInstance(Card.__table__.c.rarity.type, String)

    async def test_create_form_builds_the_selected_card_subclass(self):
        cases = (
            ("pokemon", PokemonCard, {"hp": "70"}),
            ("trainer", TrainerCard, {"is_tool": True}),
            (
                "energy",
                EnergyCard,
                {"is_special": True, "is_acespec": True, "energies_provided": "2"},
            ),
        )
        for card_type, expected_class, fields in cases:
            with self.subTest(card_type=card_type):
                pikachu = Pokemon(pokedex_id=25, name="Pikachu")
                db = SimpleNamespace(
                    add=Mock(),
                    commit=AsyncMock(),
                    execute=AsyncMock(
                        return_value=SimpleNamespace(
                            scalars=lambda: [pikachu]
                        )
                    ),
                )
                with (
                    patch.object(
                        main,
                        "get_owned_card_group",
                        new=AsyncMock(return_value=None),
                    ),
                    patch.object(
                        main,
                        "get_or_create_card_set",
                        new=AsyncMock(return_value=None),
                    ),
                ):
                    response = await main.create_card(
                        request=SimpleNamespace(),
                        name="Pikachu" if card_type == "pokemon" else "Test card",
                        card_type=card_type,
                        group_id=None,
                        quantity=1,
                        value=0,
                        picture=None,
                        db=db,
                        current_user=SimpleNamespace(id=3),
                        **fields,
                    )

                card = db.add.call_args.args[0]
                self.assertIsInstance(card, expected_class)
                self.assertEqual(card.card_type, card_type)
                self.assertEqual(card.value, 0)
                if card_type == "pokemon":
                    self.assertEqual(card.pokemons_in_art, [pikachu])
                else:
                    self.assertEqual(card.pokemons_in_art, [])
                if card_type == "energy":
                    self.assertTrue(card.is_acespec)
                    self.assertTrue(card.is_special)
                self.assertEqual(response.status_code, 303)

    def test_energy_count_is_limited_to_one_byte(self):
        self.assertEqual(main.parse_energies_provided("255"), 255)
        with self.assertRaisesRegex(HTTPException, "one byte"):
            main.parse_energies_provided("256")

    async def test_editing_type_replaces_the_row_and_keeps_shared_data(self):
        old_card = PokemonCard(
            id=12,
            name="Pikachu",
            owner_id=7,
            quantity=2,
            value=4.5,
            picture_path="uploads/pikachu.jpg",
            back_img="uploads/pikachu-back.jpg",
            gallery=["uploads/pikachu-gallery.jpg"],
            body_text="Shared rules text",
        )
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: old_card
                )
            ),
            add=Mock(),
            flush=AsyncMock(),
            delete=AsyncMock(),
            commit=AsyncMock(),
        )

        async def assign_replacement_id():
            db.add.call_args.args[0].id = 90

        db.flush.side_effect = assign_replacement_id
        with (
            patch.object(
                main,
                "get_owned_card_group",
                new=AsyncMock(return_value=None),
            ),
            patch.object(
                main,
                "get_or_create_card_set",
                new=AsyncMock(return_value=None),
            ),
        ):
            response = await main.edit_card(
                request=SimpleNamespace(),
                card_id=12,
                name="Fire Energy",
                card_type="energy",
                energy_type="fire",
                is_special=True,
                energies_provided="2",
                body_text="Shared rules text",
                quantity=2,
                value="",
                picture=None,
                db=db,
                current_user=SimpleNamespace(id=7),
            )

        replacement = db.add.call_args.args[0]
        self.assertIsInstance(replacement, EnergyCard)
        self.assertEqual(replacement.id, 90)
        self.assertEqual(replacement.body_text, "Shared rules text")
        self.assertEqual(replacement.picture_path, "uploads/pikachu.jpg")
        self.assertEqual(replacement.front_img, "uploads/pikachu.jpg")
        self.assertEqual(replacement.back_img, "uploads/pikachu-back.jpg")
        self.assertEqual(replacement.gallery, ["uploads/pikachu-gallery.jpg"])
        self.assertEqual(replacement.quantity, 2)
        self.assertEqual(replacement.value, 0)
        self.assertEqual(replacement.energies_provided, 2)
        db.delete.assert_awaited_once_with(old_card)
        self.assertEqual(response.headers["location"], "/cards/90")

    async def test_editing_card_relinks_pokemon_without_lazy_load_errors(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            async with session_factory() as session:
                user = User(username="collector", password_hash="test")
                session.add(user)
                await session.flush()

                session.add_all([
                    Pokemon(pokedex_id=150, name="Mewtwo"),
                    Pokemon(pokedex_id=151, name="Mew"),
                ])
                card = PokemonCard(
                    name="Pikachu",
                    owner_id=user.id,
                    pokemons_in_art=[],
                )
                session.add(card)
                await session.commit()

                with (
                    patch.object(
                        main,
                        "get_owned_card_group",
                        new=AsyncMock(return_value=None),
                    ),
                    patch.object(
                        main,
                        "get_or_create_card_set",
                        new=AsyncMock(return_value=None),
                    ),
                ):
                    response = await main.edit_card(
                        request=SimpleNamespace(),
                        card_id=card.id,
                        name="Mewtwo & Mew-GX",
                        card_type="pokemon",
                        display_name=None,
                        language=None,
                        condition=None,
                        artist=None,
                        is_ex=False,
                        is_big_ex=False,
                        is_mega=False,
                        is_v=False,
                        is_vmax=False,
                        is_vstar=False,
                        is_delta_species=False,
                        is_team_rocket=False,
                        is_shiny=False,
                        is_radiant=False,
                        is_dark=False,
                        is_light=False,
                        stamp=None,
                        holo_type=None,
                        card_owner_id=None,
                        energy_type_1=None,
                        energy_type_2=None,
                        rarity=None,
                        hp=None,
                        level=None,
                        stage=None,
                        evolves_from=None,
                        evolves_to=None,
                        group_id=None,
                        holo_pattern=None,
                        collection_name=None,
                        collection_number=None,
                        number=None,
                        release_year=None,
                        extra_data=None,
                        quantity=1,
                        value=0,
                        picture=None,
                        db=session,
                        current_user=SimpleNamespace(id=user.id),
                    )

                self.assertEqual(response.status_code, 303)
                self.assertEqual(
                    sorted(
                        pokemon.pokedex_id
                        for pokemon in card.pokemons_in_art
                    ),
                    [150, 151],
                )
        finally:
            await engine.dispose()

    async def test_subclasses_round_trip_through_the_shared_cards_table(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            async with session_factory() as session:
                user = User(
                    username="collector",
                    password_hash="test",
                )
                session.add(user)
                await session.flush()
                pikachu = Pokemon(
                    pokedex_id=25,
                    name="Pikachu",
                    name_en="Pikachu",
                    types=["Electric"],
                )
                session.add_all([
                    PokemonCard(
                        name="Pikachu",
                        owner_id=user.id,
                        hp=60,
                        rarity="Ultra rare",
                        pokemons_in_art=[pikachu],
                    ),
                    TrainerCard(
                        name="Potion",
                        owner_id=user.id,
                        is_supporter=False,
                        is_tool=True,
                    ),
                    EnergyCard(
                        name="Fire Energy",
                        owner_id=user.id,
                        energy_type="fire",
                        is_special=True,
                        energies_provided=1,
                    ),
                ])
                await session.commit()

            async with session_factory() as session:
                result = await session.execute(
                    select(Card)
                    .options(selectinload(Card.pokemons_in_art))
                    .order_by(Card.id)
                )
                cards = result.scalars().all()

            self.assertEqual(
                [type(card) for card in cards],
                [PokemonCard, TrainerCard, EnergyCard],
            )
            self.assertEqual(
                [card.card_type for card in cards],
                ["pokemon", "trainer", "energy"],
            )
            self.assertEqual(cards[0].hp, 60)
            self.assertEqual(cards[0].rarity, "Ultra rare")
            self.assertTrue(cards[1].is_tool)
            self.assertEqual(cards[2].energies_provided, 1)
            self.assertEqual(
                [(pokemon.pokedex_id, pokemon.name) for pokemon in cards[0].pokemons_in_art],
                [(25, "Pikachu")],
            )
        finally:
            await engine.dispose()

    def test_shared_fields_and_card_set_reference_are_inherited(self):
        for field in (
            "name",
            "display_name",
            "card_set_id",
            "number",
            "condition",
            "holo_type",
            "artist",
            "color",
            "stamp",
            "body_text",
            "extra_name_text",
            "flavor_text",
            "rarity",
            "release_year",
            "stage",
            "evolves_from",
            "evolves_to",
            "quantity",
            "front_img",
            "back_img",
            "gallery",
        ):
            with self.subTest(field=field):
                self.assertIn(field, Card.__table__.columns)
        self.assertNotIn("picture_path", Card.__table__.columns)
        self.assertNotIn("name_ptbr", Card.__table__.columns)
        self.assertNotIn("pokedex_id", Card.__table__.columns)
        self.assertNotIn("origin_region", Card.__table__.columns)
        self.assertTrue(hasattr(PokemonCard, "pokemons_in_art"))
        for field in (
            "pokedex_id",
            "name",
            "name_ptbr",
            "name_en",
            "is_baby",
            "evolution_line_dex_id",
            "evolution_line_position",
            "origin_region",
            "types",
        ):
            with self.subTest(pokemon_field=field):
                self.assertIn(field, Pokemon.__table__.columns)


if __name__ == "__main__":
    unittest.main()
