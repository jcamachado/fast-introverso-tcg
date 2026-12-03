# Fast Introverso TCG

A FastAPI application for managing a personal trading-card collection, editing
card images, and generating shareable card grids.

## Features

- Card catalog with images, display names, card language, set metadata, and
  condition presets.
- Collection groups, an ungrouped-card filter, and sorting by name, quantity,
  price, color, or collection.
- Inline quantity and price updates that save directly to the database.
- Brazilian reais (R$) and a bilingual interface (Portuguese-Brazilian by
  default, with English available from the language selector).
- Image upload and crop tools with automatic card-border detection, manual
  adjustment, and crop previews.
- Browser text recognition with TCGdex search suggestions when adding a
  detailed card.
- Downloadable grids with quantity marks and condition badges. Grids up to 25
  cards render in the browser; larger grids use the backend renderer.
- Average image colors stored as hexadecimal values for card sorting.

## Quick start

From the repository root:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. On Windows, activate the environment with
`venv\Scripts\activate` instead.

The app loads `.env` automatically. Set `DATABASE_URL` there to select a
database; without it, the app uses the local SQLite database
`sqlite+aiosqlite:///./tcg.db`. Application startup creates missing tables and
adds supported missing columns.

## Useful commands

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

Preview the average-color backfill, then run it to fill missing values:

```bash
python -m scripts.backfill_average_colors --dry-run
python -m scripts.backfill_average_colors
```

The backfill only processes cards with an empty average color. It reads card
images from `static/` and commits updates in batches.
Use `--recalculate` to recompute every card that has an image, replacing
existing values. This is useful after changing the color-averaging algorithm:

```bash
python -m scripts.backfill_average_colors --dry-run --recalculate
python -m scripts.backfill_average_colors --recalculate
```

## Project layout

- `app/main.py` — FastAPI routes, database startup, and card workflows.
- `app/models.py` — SQLAlchemy models.
- `app/templates/` — server-rendered pages.
- `app/card_metadata.py` — card metadata validation and image-color averaging.
- `app/grid_renderer.py` — backend card-grid image renderer.
- `static/` — browser scripts, translations, styles, and uploaded images.
- `tests/` — unit and route-level tests.
