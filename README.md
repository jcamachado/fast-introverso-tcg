# Fast Introverso TCG

A FastAPI application for managing a personal trading-card collection, editing
card images, and generating shareable card grids.

## Features

- Card catalog with images, display names, card language, set metadata, and
  condition presets.
- Collection groups, an ungrouped-card filter, and sorting by name, quantity,
  price, visual similarity, or collection.
- Inline quantity and price updates that save directly to the database.
- Brazilian reais (R$) and a bilingual interface (Portuguese-Brazilian by
  default, with English available from the language selector).
- Image upload and crop tools with automatic card-border detection, manual
  adjustment, and crop previews.
- Browser text recognition with TCGdex search suggestions when adding a
  detailed card.
- Downloadable grids with quantity marks and condition badges. Grids up to 25
  cards render in the browser; larger grids use the backend renderer.
- 64-column image color profiles used to order cards by visual similarity.

## Quick start

From the repository root:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. On Windows, activate the environment with
`venv\Scripts\activate` instead.

The app loads `.env` automatically. Set `DATABASE_URL` there to select a
database; without it, the app uses the local SQLite database
`sqlite+aiosqlite:///./tcg.db`. Run `alembic upgrade head` before starting the
app when creating a new database.

### Existing databases

Databases that have already been initialized by the pre-Alembic app have had
their schema changes applied during startup. Back up the database, then record
the initial Alembic baseline without changing its schema:

```bash
alembic stamp head
```

The initial baseline refuses to run as an upgrade against an existing
application schema to avoid colliding with user tables. For a database that
has not completed the previous startup migrations, first bring it up to that
schema with the previous app release; do not stamp an older schema.

### Admin dashboard

The SQLAdmin dashboard (users, cards, sets, Pokémon catalog) has its own
separate login page under the admin path and requires an admin account.
By default it mounts at `/admin`; set
`ADMIN_PATH` in `.env` to a long, hard-to-guess path (for example
`/admin-<random-string>`) to mask the real panel. When a custom path is set,
`/admin` serves a decoy honeypot login that logs attempts and never
authenticates.

## Useful commands

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

Preview the color-profile backfill, then run it to fill missing values:

```bash
python -m scripts.backfill_color_values --dry-run
python -m scripts.backfill_color_values
```

The backfill only processes cards without a color profile. It reads card images
from `static/` and commits updates in batches.
Apply Alembic migrations before running the backfill so the `color_value`
column exists.
Use `--recalculate` to recompute every card that has an image, replacing
existing profiles:

```bash
python -m scripts.backfill_color_values --dry-run --recalculate
python -m scripts.backfill_color_values --recalculate
```

## Project layout

- `app/main.py` — FastAPI routes, catalog seeding, and card workflows.
- `app/models.py` — SQLAlchemy models.
- `alembic/` — versioned database schema migrations.
- `app/templates/` — server-rendered pages.
- `app/card_metadata.py` — card metadata validation and image color profiles.
- `app/grid_renderer.py` — backend card-grid image renderer.
- `static/` — browser scripts, translations, styles, and uploaded images.
- `tests/` — unit and route-level tests.
