import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import main
from app.database import Base
from app.main import get_or_create_card_set
from app.models import Card, CardSet


class CardSetTests(unittest.IsolatedAsyncioTestCase):
    def test_set_fields_live_on_card_set_and_cards_reference_it(self):
        self.assertIn("card_set_id", Card.__table__.columns)
        self.assertNotIn("collection_name", Card.__table__.columns)
        self.assertNotIn("set_code", Card.__table__.columns)
        self.assertIn("release_year", Card.__table__.columns)
        for field in (
            "name",
            "code",
            "language",
            "display_card_total",
            "real_card_total",
            "release_year",
            "series",
            "legalities",
            "ptcgo_code",
            "release_date",
            "source_updated_at",
            "images",
            "list_of_images",
        ):
            with self.subTest(field=field):
                self.assertIn(field, CardSet.__table__.columns)
        card_set = CardSet(name="Test", total_number=100, real_total_number=110)
        self.assertEqual(card_set.display_card_total, 100)
        self.assertEqual(card_set.real_card_total, 110)

    def test_english_set_catalog_seed_is_complete_and_idempotent(self):
        catalog = [
            {
                "id": "testset",
                "name": "English Set Name",
                "series": "Test Series",
                "printedTotal": 100,
                "total": 110,
                "legalities": {"unlimited": "Legal"},
                "ptcgoCode": "TS",
                "releaseDate": "2024/01/02",
                "updatedAt": "2024/01/02 12:00:00",
                "images": {
                    "symbol": "https://example.test/symbol.png",
                    "logo": "https://example.test/logo.png",
                },
            }
        ]
        with TemporaryDirectory() as directory:
            catalog_path = Path(directory) / "en.json"
            catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
            engine = create_engine("sqlite:///:memory:")
            try:
                with engine.begin() as connection:
                    Base.metadata.create_all(connection)
                    with patch.object(main, "CARD_SET_CATALOG_PATH", catalog_path):
                        main.seed_card_set_catalog(connection)
                        main.seed_card_set_catalog(connection)

                    rows = connection.execute(
                        select(CardSet.__table__).where(
                            CardSet.__table__.c.code == "testset"
                        )
                    ).mappings().all()
                    self.assertEqual(len(rows), 1)
                    card_set = rows[0]
                    self.assertEqual(card_set["name"], "English Set Name")
                    self.assertEqual(card_set["language"], "en")
                    self.assertEqual(card_set["series"], "Test Series")
                    self.assertEqual(card_set["display_card_total"], 100)
                    self.assertEqual(card_set["real_card_total"], 110)
                    self.assertEqual(card_set["ptcgo_code"], "TS")
                    self.assertEqual(card_set["release_year"], 2024)
                    self.assertEqual(card_set["release_date"], "2024/01/02")
                    self.assertEqual(card_set["legalities"], {"unlimited": "Legal"})
                    self.assertIn("symbol", card_set["images"])
            finally:
                engine.dispose()

    async def test_resolver_creates_a_set_from_legacy_form_fields(self):
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(scalar_one_or_none=lambda: None)
            ),
            add=Mock(),
            flush=AsyncMock(),
        )

        card_set = await get_or_create_card_set(
            db,
            name="Base Set",
            code="base1",
            language="English",
            release_year=1999,
            total_number=180,
            real_total_number=200,
        )

        self.assertIsInstance(card_set, CardSet)
        self.assertEqual(card_set.name, "Base Set")
        self.assertEqual(card_set.code, "base1")
        self.assertEqual(card_set.language, "English")
        self.assertEqual(card_set.release_year, 1999)
        self.assertEqual(card_set.total_number, 180)
        self.assertEqual(card_set.real_total_number, 200)
        self.assertEqual(card_set.list_of_images, [])
        db.add.assert_called_once_with(card_set)
        db.flush.assert_awaited_once()

    async def test_resolver_uses_ptcgo_code_for_seeded_sets(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            async with session_factory() as session:
                seeded_set = CardSet(
                    name="Base",
                    code="base1",
                    language="en",
                    ptcgo_code="BS",
                    series="Base",
                )
                session.add(seeded_set)
                await session.commit()
                seeded_id = seeded_set.id

                resolved = await get_or_create_card_set(
                    session,
                    name="Base",
                    code="BS",
                    language="pt-BR",
                    release_year=1999,
                )

                self.assertEqual(resolved.id, seeded_id)
                self.assertEqual(resolved.code, "base1")
                self.assertEqual(resolved.ptcgo_code, "BS")
                self.assertEqual(resolved.language, "en")
        finally:
            await engine.dispose()

    async def test_blank_set_fields_do_not_create_a_set(self):
        db = SimpleNamespace(execute=AsyncMock(), add=Mock(), flush=AsyncMock())

        card_set = await get_or_create_card_set(
            db,
            name=" ",
            code="",
            language="English",
            release_year=1999,
        )

        self.assertIsNone(card_set)
        db.execute.assert_not_awaited()
        db.add.assert_not_called()


class SetAutocompleteTemplateTests(unittest.TestCase):
    def test_set_name_and_code_inputs_link_to_their_datalists(self):
        rendered = main.templates.get_template("_card_set_fields.html").render(
            card_conditions=[],
            card_artists=[],
            card_languages=[],
            card_language_flags={},
            card_language_flag_emojis={},
            card_language_codes=set(),
        )

        for field_id, datalist_id in (
            ("set-name", "card-set-name-options"),
            ("set-code", "card-set-code-options"),
        ):
            with self.subTest(field=field_id):
                tag = re.search(rf'<input[^>]*id="{field_id}"[^>]*>', rendered)
                self.assertIsNotNone(tag)
                self.assertIn(f'list="{datalist_id}"', tag.group(0))

        self.assertIn('id="set-name-suggestions"', rendered)
        self.assertIn('aria-controls="set-name-suggestions"', rendered)
        self.assertIn('data-card-set-artwork', rendered)
        self.assertIn('data-set-artwork-logo', rendered)
        self.assertIn('data-set-artwork-icon', rendered)

    def test_set_code_options_suggest_codes_not_names(self):
        card_set = SimpleNamespace(
            name="Twilight Masquerade",
            ptcgo_code="TWM",
            code="sv6",
            display_card_total=167,
            release_year=2024,
        )
        rendered = main.templates.get_template("_card_set_options.html").render(
            card_sets=[card_set]
        )

        self.assertIn('value="Twilight Masquerade"', rendered)
        self.assertIn('value="TWM"', rendered)
        self.assertIn('data-set-name="Twilight Masquerade"', rendered)
        self.assertNotIn('label="Twilight Masquerade"', rendered)

    def test_set_options_show_displayed_total_and_release_year(self):
        card_sets = [
            SimpleNamespace(
                name="POP Series 2",
                ptcgo_code=None,
                code="pop2",
                display_card_total=17,
                release_year=2005,
            ),
            SimpleNamespace(
                name="POP Series 3",
                ptcgo_code=None,
                code="pop3",
                display_card_total=17,
                release_year=2006,
            ),
            SimpleNamespace(
                name="Other Set",
                ptcgo_code="OS",
                code="other",
                display_card_total=100,
                release_year=2020,
            ),
        ]
        rendered = main.templates.get_template("_card_set_options.html").render(
            card_sets=card_sets
        )

        for name, code, year in (
            ("POP Series 2", "pop2", "2005"),
            ("POP Series 3", "pop3", "2006"),
        ):
            with self.subTest(set_name=name):
                self.assertIn(f'value="{name}"', rendered)
                self.assertIn(f'label="17 cards · {year}"', rendered)
                self.assertIn('data-display-total="17"', rendered)
                self.assertIn(f'data-release-year="{year}"', rendered)
                self.assertIn(f'data-set-code="{code}"', rendered)
                self.assertIn('data-set-logo="/static/template-imgs/set_img/', rendered)
                self.assertIn('data-set-icon="/static/template-imgs/set_img/', rendered)
        self.assertIn('label="100 cards · 2020"', rendered)

    def test_set_autocomplete_updates_the_side_artwork_preview(self):
        script = Path("static/card_editor.js").read_text(encoding="utf-8")
        styles = Path("static/card_editor.css").read_text(encoding="utf-8")

        self.assertIn("function showSetArtwork(option)", script)
        self.assertIn("option?.dataset.setLogo", script)
        self.assertIn("option?.dataset.setIcon", script)
        self.assertIn('artwork.className = "card-editor-set-suggestion-artwork"', script)
        self.assertIn(".card-editor-set-artwork", styles)
        self.assertIn("@media (max-width: 575.98px)", styles)


if __name__ == "__main__":
    unittest.main()
