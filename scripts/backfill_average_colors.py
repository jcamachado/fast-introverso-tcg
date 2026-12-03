import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import func, or_, select, update

from app.card_metadata import average_image_color
from app.database import SessionLocal, engine
from app.models import Card


PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATIC_ROOT = (PROJECT_ROOT / "static").resolve()
DEFAULT_BATCH_SIZE = 100


def resolve_image_path(picture_path: str) -> Path:
    stored_path = Path(picture_path)
    if stored_path.is_absolute():
        image_path = stored_path
    elif stored_path.parts and stored_path.parts[0] == "static":
        image_path = PROJECT_ROOT / stored_path
    else:
        image_path = STATIC_ROOT / stored_path

    image_path = image_path.resolve()
    try:
        image_path.relative_to(STATIC_ROOT)
    except ValueError as error:
        raise ValueError("image path is outside the static directory") from error
    return image_path


def average_image_file(image_path: Path) -> str:
    return average_image_color(image_path.read_bytes())


async def backfill_average_colors(
    batch_size: int,
    dry_run: bool,
    recalculate: bool,
) -> int:
    empty_color = or_(
        Card.average_color.is_(None),
        func.trim(Card.average_color) == "",
    )
    last_id = 0
    updated_count = 0
    missing_image_count = 0
    failed_cards = []

    async with SessionLocal() as session:
        while True:
            card_query = select(Card.id, Card.picture_path).where(Card.id > last_id)
            if not recalculate:
                card_query = card_query.where(empty_color)
            result = await session.execute(
                card_query.order_by(Card.id).limit(batch_size)
            )
            cards = result.all()
            if not cards:
                break

            last_id = cards[-1].id
            updates = []
            for card_id, picture_path in cards:
                if not picture_path:
                    missing_image_count += 1
                    continue

                try:
                    image_path = resolve_image_path(picture_path)
                    color = await asyncio.to_thread(average_image_file, image_path)
                except (OSError, ValueError) as error:
                    failed_cards.append((card_id, str(error)))
                    continue

                updates.append({"id": card_id, "average_color": color})

            if updates:
                if not dry_run:
                    await session.execute(update(Card), updates)
                    await session.commit()
                updated_count += len(updates)

    action = (
        "Would recalculate"
        if dry_run and recalculate
        else "Would update"
        if dry_run
        else "Recalculated"
        if recalculate
        else "Updated"
    )
    print(
        f"{action} {updated_count} cards; "
        f"{missing_image_count} cards have no image; "
        f"{len(failed_cards)} images failed."
    )
    for card_id, error in failed_cards:
        print(f"Card {card_id}: {error}", file=sys.stderr)

    return 1 if failed_cards else 0


async def run_backfill(
    batch_size: int,
    dry_run: bool,
    recalculate: bool,
) -> int:
    try:
        return await backfill_average_colors(batch_size, dry_run, recalculate)
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backfill missing card average colors from their images.",
        epilog="Run from the repository root with: python -m scripts.backfill_average_colors",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Number of cards to process per database batch (default: {DEFAULT_BATCH_SIZE}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Calculate colors without saving them to the database.",
    )
    parser.add_argument(
        "--recalculate",
        action="store_true",
        help="Recompute colors for every card with an image, replacing existing values.",
    )
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be greater than zero")

    engine.echo = False
    return asyncio.run(
        run_backfill(args.batch_size, args.dry_run, args.recalculate)
    )


if __name__ == "__main__":
    raise SystemExit(main())
