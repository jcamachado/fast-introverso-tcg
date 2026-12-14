# app/main.py (excerpt showing the relevant parts)
from fastapi import FastAPI, Request, Form, UploadFile, File, Depends, HTTPException, Response
from fastapi.responses import (
    HTMLResponse,
    RedirectResponse,
    PlainTextResponse,
    StreamingResponse,
)
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, PositiveInt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, inspect, func, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import selectinload
from io import BytesIO
import logging
import os
import re
import shutil
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Iterator, List, Optional, Tuple
import json
from dotenv import load_dotenv
from starlette.concurrency import run_in_threadpool

# Load environment variables
load_dotenv()

# IMPORTANT: These imports should be in this order
from app.database import engine, Base, get_db
from app.models import CardGroup, CardSet, User, Card
from app.card_updates import (
    CardQuantityUpdate,
    CardValueUpdate,
    persist_card_quantity,
    persist_card_value,
)
from app.card_metadata import (
    CARD_CONDITIONS,
    calculate_color_value,
    order_cards_by_color_proximity,
    parse_card_condition,
    parse_energy_types,
)
from app.auth import hash_password, verify_password, authenticate_user, get_current_user, get_current_admin_user
from app.admin import setup_admin
from app.tcgdex import (
    TCGdexUnavailable,
    get_card,
    search_cards,
    serialize_card_details,
    serialize_card_result,
)
from app.crop_utils import (
    card_image_extension,
    card_name_from_filename,
    is_jpeg_upload,
)
from app.profile_utils import normalize_social_handle, profile_image_extension
from app.grid_renderer import GridCard, GridTooLargeError, create_card_grid

app = FastAPI(title="TCG Collection Manager")
logger = logging.getLogger(__name__)

CARD_GROUP_COLORS = (
    {"name": "Red", "value": "#B91C1C", "text_color": "#FFFFFF"},
    {"name": "Orange", "value": "#C2410C", "text_color": "#FFFFFF"},
    {"name": "Amber", "value": "#A16207", "text_color": "#FFFFFF"},
    {"name": "Green", "value": "#15803D", "text_color": "#FFFFFF"},
    {"name": "Teal", "value": "#0F766E", "text_color": "#FFFFFF"},
    {"name": "Blue", "value": "#0369A1", "text_color": "#FFFFFF"},
    {"name": "Indigo", "value": "#4338CA", "text_color": "#FFFFFF"},
    {"name": "Purple", "value": "#7E22CE", "text_color": "#FFFFFF"},
    {"name": "Pink", "value": "#BE185D", "text_color": "#FFFFFF"},
    {"name": "Slate", "value": "#475569", "text_color": "#FFFFFF"},
    {"name": "Light Red", "value": "#FECACA", "text_color": "#7F1D1D"},
    {"name": "Light Orange", "value": "#FED7AA", "text_color": "#7C2D12"},
    {"name": "Light Yellow", "value": "#FEF08A", "text_color": "#713F12"},
    {"name": "Light Green", "value": "#BBF7D0", "text_color": "#14532D"},
    {"name": "Light Blue", "value": "#BFDBFE", "text_color": "#1E3A8A"},
    {"name": "Light Purple", "value": "#DDD6FE", "text_color": "#4C1D95"},
)
CARD_GROUP_COLOR_VALUES = {color["value"] for color in CARD_GROUP_COLORS}
CARD_GROUP_TEXT_COLORS = {
    color["value"]: color["text_color"] for color in CARD_GROUP_COLORS
}
GRID_LANGUAGES = (
    {"code": "pt-BR", "name": "Português (Brasil)"},
    {"code": "en", "name": "English"},
)
GRID_LANGUAGE_CODES = {language["code"] for language in GRID_LANGUAGES}
POKEMON_REGIONS = (
    {"id": 1, "name": "Kanto"},
    {"id": 2, "name": "Johto"},
    {"id": 3, "name": "Hoenn"},
    {"id": 4, "name": "Sinnoh"},
    {"id": 5, "name": "Unova"},
    {"id": 6, "name": "Kalos"},
    {"id": 7, "name": "Alola"},
    {"id": 8, "name": "Galar"},
    {"id": 9, "name": "Hisui"},
    {"id": 10, "name": "Paldea"},
)
POKEMON_REGION_NAMES = {
    region["id"]: region["name"] for region in POKEMON_REGIONS
}

# Static files
os.makedirs("static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates
templates = Jinja2Templates(directory="app/templates")


class CardGridRequest(BaseModel):
    card_ids: List[PositiveInt] = Field(min_length=26, max_length=10_000)
    group_id: Optional[PositiveInt] = None


# Setup admin - wrap in try/except for safety
try:
    setup_admin(app)
    print("✓ Admin panel mounted at /admin")
except Exception as e:
    print(f"⚠️ Admin setup failed: {e}")
    print("Continuing without admin panel...")

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        def add_missing_profile_columns(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("users")
            }
            profile_columns = {
                "display_name": "VARCHAR(80)",
                "store_name": "VARCHAR(80)",
                "profile_image_path": "VARCHAR(255)",
                "instagram_handle": "VARCHAR(30)",
                "x_handle": "VARCHAR(15)",
                "grid_language": "VARCHAR(10) NOT NULL DEFAULT 'pt-BR'",
            }
            for name, column_type in profile_columns.items():
                if name not in columns:
                    sync_conn.exec_driver_sql(
                        f"ALTER TABLE users ADD COLUMN {name} {column_type}"
                    )

        await conn.run_sync(add_missing_profile_columns)

        def add_missing_card_display_name(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("cards")
            }
            if "display_name" not in columns:
                sync_conn.exec_driver_sql(
                    "ALTER TABLE cards ADD COLUMN display_name VARCHAR(100)"
                )

        await conn.run_sync(add_missing_card_display_name)

        def add_missing_card_language(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("cards")
            }
            if "language" not in columns:
                sync_conn.exec_driver_sql(
                    "ALTER TABLE cards ADD COLUMN language VARCHAR(30)"
                )

        await conn.run_sync(add_missing_card_language)

        def add_missing_card_metadata_columns(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("cards")
            }
            card_metadata_columns = {
                "pokedex_id": "INTEGER",
                "evolution_line_id": "INTEGER",
                "evolution_line_position": "VARCHAR(30)",
                "condition": "VARCHAR(30)",
                "artist": "VARCHAR(100)",
                "is_ex": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_big_ex": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_mega": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_v": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_vmax": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_vstar": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_delta_species": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_team_rocket": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_shiny": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_radiant": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_dark": "BOOLEAN NOT NULL DEFAULT FALSE",
                "is_light": "BOOLEAN NOT NULL DEFAULT FALSE",
                "stamp": "VARCHAR(50)",
                "holo_type": "VARCHAR(50)",
                "card_owner_id": "INTEGER",
                "energy_types": "JSON",
                "color_value": "JSON",
                "extra_text_name": "VARCHAR(100)",
                "rarity": "INTEGER",
                "hp": "INTEGER",
                "level": "INTEGER",
                "origin_region": "INTEGER",
            }
            for name, column_type in card_metadata_columns.items():
                if name not in columns:
                    sync_conn.exec_driver_sql(
                        f"ALTER TABLE cards ADD COLUMN {name} {column_type}"
                    )

        await conn.run_sync(add_missing_card_metadata_columns)

        def add_card_set_reference_and_backfill(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("cards")
            }
            if "card_set_id" not in columns:
                sync_conn.exec_driver_sql(
                    "ALTER TABLE cards ADD COLUMN card_set_id INTEGER "
                    "REFERENCES card_sets(id) ON DELETE SET NULL"
                )
                columns.add("card_set_id")

            if "collection_name" not in columns:
                return

            legacy_set_fields = [
                field if field in columns else f"NULL AS {field}"
                for field in ("collection_name", "set_code", "language", "release_year")
            ]
            legacy_cards = sync_conn.execute(
                text(
                    "SELECT id, "
                    + ", ".join(legacy_set_fields)
                    + " "
                    "FROM cards WHERE card_set_id IS NULL"
                )
            ).mappings().all()
            for card in legacy_cards:
                name = (card["collection_name"] or "").strip()
                code = (card["set_code"] or "").strip() or None
                language = (card["language"] or "").strip() or None
                if not name and not code:
                    continue
                name = name or code

                where = []
                values = {"name": name, "code": code}
                if code is None:
                    where.append("code IS NULL")
                    where.append("name = :name")
                else:
                    where.append("code = :code")
                if language is None:
                    where.append("language IS NULL")
                else:
                    where.append("language = :language")
                    values["language"] = language

                card_set_id = sync_conn.execute(
                    text(
                        "SELECT id FROM card_sets WHERE "
                        + " AND ".join(where)
                        + " LIMIT 1"
                    ),
                    values,
                ).scalar_one_or_none()
                if card_set_id is None:
                    sync_conn.execute(
                        text(
                            "INSERT INTO card_sets "
                            "(name, code, language, release_year) "
                            "VALUES (:name, :code, :language, :release_year)"
                        ),
                        {
                            "name": name,
                            "code": code,
                            "language": language,
                            "release_year": card["release_year"],
                        },
                    )
                    card_set_id = sync_conn.execute(
                        text(
                            "SELECT id FROM card_sets WHERE "
                            + " AND ".join(where)
                            + " LIMIT 1"
                        ),
                        values,
                    ).scalar_one()

                sync_conn.execute(
                    text("UPDATE cards SET card_set_id = :set_id WHERE id = :card_id"),
                    {"set_id": card_set_id, "card_id": card["id"]},
                )

        await conn.run_sync(add_card_set_reference_and_backfill)

        def add_missing_card_group_column(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("cards")
            }
            if "group_id" not in columns:
                sync_conn.exec_driver_sql(
                    "ALTER TABLE cards ADD COLUMN group_id INTEGER "
                    "REFERENCES card_groups(id) ON DELETE SET NULL"
                )

        await conn.run_sync(add_missing_card_group_column)

        def add_missing_card_group_color(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("card_groups")
            }
            if "color" not in columns:
                sync_conn.exec_driver_sql(
                    "ALTER TABLE card_groups ADD COLUMN color VARCHAR(7) "
                    "NOT NULL DEFAULT '#475569'"
                )

        await conn.run_sync(add_missing_card_group_color)

        def add_missing_card_group_description(sync_conn):
            columns = {
                column["name"]
                for column in inspect(sync_conn).get_columns("card_groups")
            }
            if "description" not in columns:
                sync_conn.exec_driver_sql(
                    "ALTER TABLE card_groups ADD COLUMN description VARCHAR(300)"
                )

        await conn.run_sync(add_missing_card_group_description)

# ====== AUTH ROUTES ======

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    user = await authenticate_user(db, username, password)
    if not user:
        return templates.TemplateResponse(
            "login.html", 
            {"request": request, "error": "Invalid credentials"}
        )
    
    response = RedirectResponse(url="/home", status_code=303)
    response.set_cookie(key="user_id", value=str(user.id))
    return response

@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/login")
    response.delete_cookie("user_id")
    return response

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "is_register": True})

@app.post("/register")
async def register(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    # Check if user exists
    result = await db.execute(select(User).where(User.username == username))
    if result.scalar_one_or_none():
        return templates.TemplateResponse(
            "login.html", 
            {"request": request, "is_register": True, "error": "Username already exists"}
        )
    
    # Create user
    new_user = User(
        username=username,
        password_hash=hash_password(password),
        is_admin=False
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    response = RedirectResponse(url="/login", status_code=303)
    response.set_cookie(key="user_id", value=str(new_user.id))
    return response

# ====== CRUD ROUTES ======

@app.get("/home", response_class=HTMLResponse)
async def home(request: Request, current_user: User = Depends(get_current_user)):
    return templates.TemplateResponse("home.html", {"request": request, "user": current_user})

@app.get("/profile", response_class=HTMLResponse)
async def profile_page(
    request: Request,
    saved: bool = False,
    current_user: User = Depends(get_current_user)
):
    return templates.TemplateResponse(
        "profile.html",
        {
            "request": request,
            "user": current_user,
            "saved": saved,
            "grid_languages": GRID_LANGUAGES,
        }
    )

@app.post("/profile")
async def update_profile(
    request: Request,
    display_name: str = Form(...),
    store_name: str = Form(""),
    instagram_handle: str = Form(""),
    x_handle: str = Form(""),
    grid_language: str = Form("pt-BR"),
    avatar: UploadFile = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    form_values = {
        "display_name": display_name,
        "store_name": store_name,
        "instagram_handle": instagram_handle,
        "x_handle": x_handle,
        "grid_language": grid_language,
    }

    try:
        display_name = display_name.strip()
        if not display_name or len(display_name) > 80:
            raise ValueError("Enter a name between 1 and 80 characters.")

        store_name = store_name.strip()
        if len(store_name) > 80:
            raise ValueError("Store name must be 80 characters or fewer.")

        instagram_handle = normalize_social_handle("instagram", instagram_handle)
        x_handle = normalize_social_handle("x", x_handle)
        grid_language = grid_language.strip()
        if grid_language not in GRID_LANGUAGE_CODES:
            raise ValueError("Choose Portuguese (Brazil) or English for the grid.")

        image_content = None
        image_extension = None
        if avatar and avatar.filename:
            image_content = await avatar.read(5 * 1024 * 1024 + 1)
            if len(image_content) > 5 * 1024 * 1024:
                raise ValueError("Profile images must be 5 MB or smaller.")
            image_extension = profile_image_extension(
                avatar.content_type,
                image_content
            )
    except ValueError as error:
        return templates.TemplateResponse(
            "profile.html",
            {
                "request": request,
                "user": current_user,
                "error": str(error),
                "form_values": form_values,
                "grid_languages": GRID_LANGUAGES,
            },
            status_code=422,
        )

    old_image_path = current_user.profile_image_path
    new_image_path = None
    absolute_image_path = None
    if image_content is not None and image_extension is not None:
        filename = f"{uuid.uuid4().hex}{image_extension}"
        new_image_path = f"uploads/avatars/{filename}"
        absolute_image_path = os.path.join("static", new_image_path)
        os.makedirs(os.path.dirname(absolute_image_path), exist_ok=True)
        with open(absolute_image_path, "wb") as image_file:
            image_file.write(image_content)

    current_user.display_name = display_name
    current_user.store_name = store_name or None
    current_user.instagram_handle = instagram_handle
    current_user.x_handle = x_handle
    current_user.grid_language = grid_language
    if new_image_path:
        current_user.profile_image_path = new_image_path

    try:
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()
        if absolute_image_path and os.path.exists(absolute_image_path):
            os.remove(absolute_image_path)
        raise

    if new_image_path and old_image_path:
        avatar_dir = os.path.abspath(os.path.join("static", "uploads", "avatars"))
        old_absolute_path = os.path.abspath(os.path.join("static", old_image_path))
        if (
            os.path.commonpath((avatar_dir, old_absolute_path)) == avatar_dir
            and os.path.isfile(old_absolute_path)
        ):
            os.remove(old_absolute_path)

    return RedirectResponse(url="/profile?saved=true", status_code=303)

async def list_user_card_groups(db: AsyncSession, user_id: int):
    result = await db.execute(
        select(CardGroup)
        .where(CardGroup.owner_id == user_id)
        .order_by(CardGroup.name)
    )
    return result.scalars().all()


async def get_owned_card_group(
    db: AsyncSession,
    user_id: int,
    group_id: Optional[str]
) -> Optional[CardGroup]:
    if not group_id:
        return None
    try:
        numeric_group_id = int(group_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail="Invalid card group.") from error

    result = await db.execute(
        select(CardGroup).where(
            CardGroup.id == numeric_group_id,
            CardGroup.owner_id == user_id
        )
    )
    group = result.scalar_one_or_none()
    if group is None:
        raise HTTPException(status_code=422, detail="Invalid card group.")
    return group


def parse_optional_form_int(
    value: Optional[str],
    field_name: str,
    minimum: Optional[int] = None,
) -> Optional[int]:
    if value is None or not value.strip():
        return None

    try:
        parsed_value = int(value)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} must be an integer.",
        ) from error

    if minimum is not None and parsed_value < minimum:
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} must be at least {minimum}.",
        )
    return parsed_value


async def get_or_create_card_set(
    db: AsyncSession,
    *,
    name: Optional[str],
    code: Optional[str],
    language: Optional[str],
    release_year: Optional[int],
) -> Optional[CardSet]:
    provided_name = (name or "").strip()
    set_code = (code or "").strip() or None
    set_language = (language or "").strip() or None
    if not provided_name and not set_code:
        return None
    set_name = provided_name or set_code or ""

    filters = [
        CardSet.language.is_(None)
        if set_language is None
        else CardSet.language == set_language
    ]
    if set_code is None:
        filters.extend([CardSet.code.is_(None), CardSet.name == set_name])
    else:
        filters.append(CardSet.code == set_code)

    result = await db.execute(select(CardSet).where(*filters).limit(1))
    card_set = result.scalar_one_or_none()
    if card_set is None:
        card_set = CardSet(
            name=set_name,
            code=set_code,
            language=set_language,
            release_year=release_year,
            list_of_images=[],
        )
        db.add(card_set)
        await db.flush()
    else:
        if provided_name:
            card_set.name = provided_name
        if release_year is not None:
            card_set.release_year = release_year
        if card_set.list_of_images is None:
            card_set.list_of_images = []
    return card_set


@app.get("/cards", response_class=HTMLResponse)
async def list_cards(
    request: Request, 
    group_id: Optional[str] = None,
    sort_by: str = "name",
    sort_order: str = "asc",
    group_created: bool = False,
    group_updated: bool = False,
    group_error: Optional[str] = None,
    edit_group: bool = False,
    group_edit_error: Optional[str] = None,
    bulk_added: int = 0,
    bulk_ignored: int = 0,
    bulk_error: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    sort_columns = {
        "name": func.coalesce(func.nullif(Card.display_name, ""), Card.name),
        "quantity": Card.quantity,
        "price": Card.value,
        "collection": CardSet.name,
    }
    if sort_by not in {*sort_columns, "color"}:
        raise HTTPException(status_code=422, detail="Invalid card sort field.")
    if sort_order not in {"asc", "desc"}:
        raise HTTPException(status_code=422, detail="Invalid card sort order.")

    groups = await list_user_card_groups(db, current_user.id)
    show_ungrouped = group_id == "ungrouped"
    selected_group = (
        None
        if show_ungrouped
        else await get_owned_card_group(db, current_user.id, group_id)
    )
    card_query = (
        select(Card)
        .options(selectinload(Card.group), selectinload(Card.card_set))
        .where(Card.owner_id == current_user.id)
    )
    if selected_group is not None:
        card_query = card_query.where(Card.group_id == selected_group.id)
    elif show_ungrouped:
        card_query = card_query.where(Card.group_id.is_(None))
    if sort_by == "collection":
        card_query = card_query.outerjoin(Card.card_set)

    if sort_by == "color":
        result = await db.execute(card_query.order_by(Card.id.asc()))
    else:
        sort_column = sort_columns[sort_by]
        sort_expression = (
            sort_column.desc() if sort_order == "desc" else sort_column.asc()
        )
        order_expressions = []
        if sort_by in {"quantity", "price", "collection"}:
            order_expressions.append(sort_column.is_(None).asc())
        order_expressions.append(sort_expression)
        if sort_by == "collection":
            collection_number = (
                Card.collection_number.desc()
                if sort_order == "desc"
                else Card.collection_number.asc()
            )
            order_expressions.extend(
                [Card.collection_number.is_(None).asc(), collection_number]
            )
        order_expressions.append(Card.name.asc())
        result = await db.execute(card_query.order_by(*order_expressions))
    cards = result.scalars().all()
    if sort_by == "color":
        cards = await run_in_threadpool(
            order_cards_by_color_proximity,
            cards,
            sort_order == "desc",
        )
    
    # Add image placeholder logic
    for card in cards:
        if not card.picture_path or not os.path.exists(f"static/{card.picture_path}"):
            card.has_image = False
        else:
            card.has_image = True
    
    return templates.TemplateResponse(
        "cards.html", 
        {
            "request": request,
            "cards": cards,
            "groups": groups,
            "group_colors": CARD_GROUP_COLORS,
            "group_color_text": CARD_GROUP_TEXT_COLORS,
            "selected_group": selected_group,
            "show_ungrouped": show_ungrouped,
            "sort_by": sort_by,
            "sort_order": sort_order,
            "group_created": group_created,
            "group_updated": group_updated,
            "group_error": group_error,
            "edit_group": edit_group,
            "group_edit_error": group_edit_error,
            "bulk_added": bulk_added,
            "bulk_ignored": bulk_ignored,
            "bulk_error": bulk_error,
            "user": current_user,
        }
    )

@app.post("/cards/groups")
async def create_card_group(
    group_name: str = Form(...),
    description: Optional[str] = Form(None),
    color: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    group_name = group_name.strip()
    description = description.strip() if description else None
    if not group_name or len(group_name) > 50:
        return RedirectResponse("/cards?group_error=invalid", status_code=303)
    if description and len(description) > 300:
        return RedirectResponse("/cards?group_error=description", status_code=303)
    if color not in CARD_GROUP_COLOR_VALUES:
        return RedirectResponse("/cards?group_error=color", status_code=303)

    existing_group = await db.execute(
        select(CardGroup.id).where(
            CardGroup.owner_id == current_user.id,
            CardGroup.name == group_name
        )
    )
    if existing_group.scalar_one_or_none() is not None:
        return RedirectResponse("/cards?group_error=duplicate", status_code=303)

    group = CardGroup(
        name=group_name,
        description=description or None,
        color=color,
        owner_id=current_user.id,
    )
    db.add(group)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return RedirectResponse("/cards?group_error=duplicate", status_code=303)

    await db.refresh(group)
    return RedirectResponse(
        f"/cards?group_id={group.id}&group_created=true",
        status_code=303
    )

@app.post("/cards/groups/{group_id}/edit")
async def edit_card_group(
    group_id: int,
    group_name: str = Form(...),
    description: Optional[str] = Form(None),
    color: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    group = await get_owned_card_group(db, current_user.id, str(group_id))
    group_name = group_name.strip()
    description = description.strip() if description else None
    edit_url = f"/cards?group_id={group.id}&edit_group=true"

    if not group_name or len(group_name) > 50:
        return RedirectResponse(f"{edit_url}&group_edit_error=invalid", status_code=303)
    if description and len(description) > 300:
        return RedirectResponse(f"{edit_url}&group_edit_error=description", status_code=303)
    if color not in CARD_GROUP_COLOR_VALUES:
        return RedirectResponse(f"{edit_url}&group_edit_error=color", status_code=303)

    duplicate = await db.execute(
        select(CardGroup.id).where(
            CardGroup.owner_id == current_user.id,
            CardGroup.name == group_name,
            CardGroup.id != group.id,
        )
    )
    if duplicate.scalar_one_or_none() is not None:
        return RedirectResponse(f"{edit_url}&group_edit_error=duplicate", status_code=303)

    group.name = group_name
    group.description = description or None
    group.color = color
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return RedirectResponse(f"{edit_url}&group_edit_error=duplicate", status_code=303)

    return RedirectResponse(
        f"/cards?group_id={group.id}&group_updated=true",
        status_code=303
    )


@app.post("/cards/add-to-group")
async def add_selected_cards_to_group(
    selected_ids: str = Form(...),
    group_id: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        card_ids = {
            int(value)
            for value in selected_ids.split(",")
            if value.strip()
        }
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail="Invalid selected card IDs.",
        ) from error
    if not card_ids:
        raise HTTPException(
            status_code=422,
            detail="Select at least one card to add to a group.",
        )

    group = await get_owned_card_group(db, current_user.id, group_id)
    if group is None:
        raise HTTPException(status_code=422, detail="Choose a group.")

    result = await db.execute(
        select(Card).where(
            Card.id.in_(card_ids),
            Card.owner_id == current_user.id,
        )
    )
    cards = result.scalars().all()
    if len(cards) != len(card_ids):
        raise HTTPException(status_code=404, detail="One or more cards were not found.")

    for card in cards:
        card.group_id = group.id
    await db.commit()

    return {
        "group_id": group.id,
        "group_name": group.name,
        "group_color": group.color,
        "group_text_color": CARD_GROUP_TEXT_COLORS.get(group.color, "#1f2937"),
        "count": len(cards),
    }


@app.post("/cards/share")
async def share_cards(
    request: Request,
    selected_ids: Optional[List[int]] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not selected_ids:
        return RedirectResponse(url="/cards", status_code=303)
    
    result = await db.execute(
        select(Card)
        .options(selectinload(Card.card_set))
        .where(Card.id.in_(selected_ids), Card.owner_id == current_user.id)
    )
    cards = result.scalars().all()
    
    lines = []
    for card in cards:
        # Flatten all fields into a string
        fields = [
            card.name,
            card.display_name or "",
            card.language or "",
            card.variant or "",
            card.card_set.name if card.card_set else "",
            card.number or "",
            card.collection_number or "",
            card.picture_path or "",
            str(card.quantity),
            f"R$ {card.value}",
            json.dumps(card.extra_data) if card.extra_data else ""
        ]
        lines.append(" | ".join(fields))
    
    output = "\n".join(lines)
    filename = f"shared_cards_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    
    # Save to file
    os.makedirs("static/exports", exist_ok=True)
    with open(f"static/exports/{filename}", "w") as f:
        f.write(output)
    
    return PlainTextResponse(output, media_type="text/plain")


def _resolve_grid_asset_path(relative_path: Optional[str]) -> Optional[Path]:
    if not relative_path:
        return None
    static_root = os.path.realpath("static")
    try:
        asset_path = os.path.realpath(os.path.join(static_root, relative_path))
        if os.path.commonpath((static_root, asset_path)) != static_root:
            return None
    except (OSError, ValueError):
        return None
    return Path(asset_path) if os.path.isfile(asset_path) else None


def _stream_grid_file(output_file: BinaryIO) -> Iterator[bytes]:
    try:
        while chunk := output_file.read(1024 * 1024):
            yield chunk
    finally:
        output_file.close()


@app.post("/api/cards/grid")
async def create_server_card_grid(
    payload: CardGridRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if len(set(payload.card_ids)) != len(payload.card_ids):
        raise HTTPException(status_code=422, detail="Selected card IDs must be unique.")

    selected_group = await get_owned_card_group(
        db,
        current_user.id,
        str(payload.group_id) if payload.group_id is not None else None,
    )
    cards_by_id = {}
    for batch_start in range(0, len(payload.card_ids), 500):
        batch_ids = payload.card_ids[batch_start:batch_start + 500]
        result = await db.execute(
            select(Card).where(
                Card.owner_id == current_user.id,
                Card.id.in_(batch_ids),
            )
        )
        cards_by_id.update((card.id, card) for card in result.scalars().all())

    if len(cards_by_id) != len(payload.card_ids):
        raise HTTPException(status_code=404, detail="One or more selected cards were not found.")

    cards = [cards_by_id[card_id] for card_id in payload.card_ids]
    if selected_group and any(card.group_id != selected_group.id for card in cards):
        raise HTTPException(status_code=404, detail="One or more selected cards were not found.")

    grid_cards = [
        GridCard(
            name=card.display_name or card.name,
            quantity=card.quantity if card.quantity is not None else 0,
            image_path=_resolve_grid_asset_path(card.picture_path),
            has_image=bool(card.picture_path),
            condition=card.condition,
        )
        for card in cards
    ]
    try:
        rendered = await run_in_threadpool(
            create_card_grid,
            grid_cards,
            description=(
                selected_group.description or ""
                if selected_group
                else ""
            ),
            store_name=current_user.store_name or "",
            instagram_handle=current_user.instagram_handle or "",
            x_handle=current_user.x_handle or "",
            profile_name=current_user.display_name or current_user.username,
            avatar_path=_resolve_grid_asset_path(current_user.profile_image_path),
            background_color=selected_group.color if selected_group else None,
            text_color=(
                CARD_GROUP_TEXT_COLORS.get(selected_group.color, "#1f2937")
                if selected_group
                else None
            ),
            grid_language=getattr(current_user, "grid_language", "pt-BR"),
        )
    except GridTooLargeError as error:
        raise HTTPException(status_code=413, detail=str(error)) from error

    output_file = tempfile.TemporaryFile(mode="w+b")
    output_ready = False
    try:
        await run_in_threadpool(
            rendered.image.save,
            output_file,
            format="PNG",
            compress_level=1,
        )
        output_file.seek(0)
        output_ready = True
    finally:
        rendered.image.close()
        if not output_ready:
            output_file.close()

    return StreamingResponse(
        _stream_grid_file(output_file),
        media_type="image/png",
        headers={
            "Content-Disposition": 'attachment; filename="selected-cards-grid.png"',
            "Cache-Control": "private, no-store",
            "X-Grid-Columns": str(rendered.columns),
            "X-Grid-Rows": str(rendered.rows),
            "X-Grid-Failed-Images": str(rendered.failed_image_count),
        },
    )

@app.get("/cards/create", response_class=HTMLResponse)
async def create_card_page(
    request: Request,
    group_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    groups = await list_user_card_groups(db, current_user.id)
    selected_group = await get_owned_card_group(
        db,
        current_user.id,
        str(group_id) if group_id is not None else None
    )
    return templates.TemplateResponse(
        "create.html",
        {
            "request": request,
            "user": current_user,
            "groups": groups,
            "selected_group": selected_group,
            "card_conditions": CARD_CONDITIONS,
            "pokemon_regions": POKEMON_REGIONS,
        }
    )

@app.get("/cards/add-images", response_class=HTMLResponse)
async def add_images_page(
    request: Request,
    group_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    groups = await list_user_card_groups(db, current_user.id)
    selected_group = await get_owned_card_group(db, current_user.id, group_id)
    return templates.TemplateResponse(
        "add_images.html",
        {
            "request": request,
            "user": current_user,
            "groups": groups,
            "selected_group": selected_group,
        }
    )

@app.post("/cards/add-images")
async def add_cards_from_images(
    pictures: List[UploadFile] = File(...),
    group_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    group = await get_owned_card_group(db, current_user.id, group_id)
    written_paths = []
    added_count = 0
    ignored_count = 0
    os.makedirs("static/uploads", exist_ok=True)

    try:
        for picture in pictures:
            try:
                name = card_name_from_filename(picture.filename or "")
            except ValueError:
                ignored_count += 1
                continue

            content = await picture.read()
            try:
                extension = card_image_extension(picture.content_type, content)
                color_value = await run_in_threadpool(calculate_color_value, content)
            except ValueError:
                ignored_count += 1
                continue

            filename = f"{uuid.uuid4().hex}{extension}"
            file_path = os.path.join("static", "uploads", filename)
            written_paths.append(file_path)
            with open(file_path, "wb") as image_file:
                image_file.write(content)

            db.add(Card(
                name=name,
                picture_path=f"uploads/{filename}",
                color_value=color_value,
                owner_id=current_user.id,
                group_id=group.id if group else None,
            ))
            added_count += 1

        if not added_count:
            destination = f"/cards?bulk_error=no-valid-images&bulk_ignored={ignored_count}"
            if group:
                destination += f"&group_id={group.id}"
            return RedirectResponse(url=destination, status_code=303)

        await db.commit()
    except Exception:
        await db.rollback()
        for file_path in written_paths:
            try:
                os.remove(file_path)
            except FileNotFoundError:
                pass
            except OSError:
                logger.exception("Could not remove failed card image upload %s", file_path)
        logger.exception("Failed to save uploaded card images for user %s", current_user.id)
        destination = f"/cards?bulk_error=save-failed&bulk_ignored={ignored_count}"
        if group:
            destination += f"&group_id={group.id}"
        return RedirectResponse(url=destination, status_code=303)

    destination = f"/cards?bulk_added={added_count}&bulk_ignored={ignored_count}"
    if group:
        destination += f"&group_id={group.id}"
    return RedirectResponse(url=destination, status_code=303)

@app.get("/api/tcgdex/cards")
async def search_tcgdex_cards(
    q: str,
    current_user: User = Depends(get_current_user)
):
    query = q.strip()
    if len(query) < 2 or len(query) > 80:
        raise HTTPException(status_code=422, detail="Search terms must be 2 to 80 characters.")

    try:
        cards = await search_cards(query)
    except TCGdexUnavailable as error:
        raise HTTPException(
            status_code=502,
            detail="TCGdex is unavailable. Please try again later."
        ) from error

    return [serialize_card_result(card) for card in cards]

@app.get("/api/tcgdex/cards/{card_id}")
async def get_tcgdex_card(
    card_id: str,
    current_user: User = Depends(get_current_user)
):
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", card_id):
        raise HTTPException(status_code=422, detail="Invalid TCGdex card ID.")

    try:
        card = await get_card(card_id)
    except TCGdexUnavailable as error:
        raise HTTPException(
            status_code=502,
            detail="TCGdex is unavailable. Please try again later."
        ) from error

    if card is None:
        raise HTTPException(status_code=404, detail="TCGdex card not found.")

    return serialize_card_details(card)

@app.get("/cards/crop_card", response_class=HTMLResponse)
async def crop_card_page(
    request: Request,
    card_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    crop_card = None
    if card_id is not None:
        result = await db.execute(
            select(Card).where(
                Card.id == card_id,
                Card.owner_id == current_user.id,
            )
        )
        crop_card = result.scalar_one_or_none()
        if crop_card is None:
            raise HTTPException(status_code=404, detail="Card not found")
        if _resolve_grid_asset_path(crop_card.picture_path) is None:
            raise HTTPException(status_code=404, detail="Card image not found")

    return templates.TemplateResponse(
        "crop_cards.html",
        {
            "request": request,
            "user": current_user,
            "crop_card": crop_card,
        }
    )

async def read_crop_image_uploads(
    names: List[str],
    pictures: List[UploadFile],
    allow_original_formats: bool = False,
) -> List[Tuple[str, bytes, str]]:
    if not pictures or len(names) != len(pictures):
        raise HTTPException(
            status_code=422,
            detail="Each image must have a matching filename."
        )

    uploads = []
    for name, picture in zip(names, pictures):
        try:
            card_name = card_name_from_filename(name)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

        content = await picture.read()
        if allow_original_formats:
            try:
                extension = card_image_extension(picture.content_type, content)
            except ValueError as error:
                raise HTTPException(status_code=415, detail=str(error)) from error
        else:
            if not is_jpeg_upload(picture.content_type, content):
                raise HTTPException(
                    status_code=415,
                    detail="Cropped images must be JPEG files."
                )
            extension = ".jpg"
        uploads.append((card_name, content, extension))
    return uploads

@app.post("/api/crops/save")
async def save_cropped_cards(
    names: List[str] = Form(...),
    pictures: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    uploads = await read_crop_image_uploads(names, pictures)
    cards = []
    written_paths = []
    os.makedirs("static/uploads", exist_ok=True)

    try:
        for name, content, extension in uploads:
            try:
                color_value = await run_in_threadpool(
                    calculate_color_value, content
                )
            except ValueError as error:
                raise HTTPException(
                    status_code=415,
                    detail="The uploaded image could not be decoded safely.",
                ) from error

            filename = f"{uuid.uuid4().hex}{extension}"
            file_path = os.path.join("static", "uploads", filename)
            written_paths.append(file_path)
            with open(file_path, "wb") as image_file:
                image_file.write(content)
            cards.append(Card(
                name=name,
                picture_path=f"uploads/{filename}",
                color_value=color_value,
                owner_id=current_user.id
            ))

        db.add_all(cards)
        await db.commit()
    except Exception:
        await db.rollback()
        for file_path in written_paths:
            if os.path.exists(file_path):
                os.remove(file_path)
        raise

    return {
        "cards": [
            {"id": card.id, "name": card.name}
            for card in cards
        ]
    }


@app.put("/api/cards/{card_id}/image")
async def update_card_image(
    card_id: int,
    picture: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Card).where(
            Card.id == card_id,
            Card.owner_id == current_user.id,
        )
    )
    card = result.scalar_one_or_none()
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    content = await picture.read()
    if not is_jpeg_upload(picture.content_type, content):
        raise HTTPException(
            status_code=415,
            detail="Cropped images must be JPEG files.",
        )
    try:
        color_value = await run_in_threadpool(calculate_color_value, content)
    except ValueError as error:
        raise HTTPException(
            status_code=415,
            detail="The uploaded image could not be decoded safely.",
        ) from error

    old_image_path = _resolve_grid_asset_path(card.picture_path)
    filename = f"{uuid.uuid4().hex}.jpg"
    file_path = os.path.join("static", "uploads", filename)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    try:
        with open(file_path, "wb") as image_file:
            image_file.write(content)
        card.picture_path = f"uploads/{filename}"
        card.color_value = color_value
        card.updated_at = datetime.utcnow()
        await db.commit()
    except Exception:
        await db.rollback()
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                logger.exception("Could not remove incomplete card image %s", file_path)
        raise

    if old_image_path is not None:
        try:
            old_image_path.unlink()
        except OSError:
            logger.exception("Could not remove replaced card image %s", old_image_path)

    return {
        "card_id": card.id,
        "picture_path": card.picture_path,
        "color_value": card.color_value,
    }

@app.post("/api/crops/download")
async def download_cropped_cards(
    names: List[str] = Form(...),
    pictures: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user)
):
    uploads = await read_crop_image_uploads(
        names,
        pictures,
        allow_original_formats=True,
    )
    archive = BytesIO()
    used_names = set()

    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for name, content, extension in uploads:
            archive_name = f"{name}{extension}"
            suffix = 2
            while archive_name in used_names:
                archive_name = f"{name} ({suffix}){extension}"
                suffix += 1
            used_names.add(archive_name)
            zip_file.writestr(archive_name, content)

    return Response(
        content=archive.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="cartas_recortadas.zip"'}
    )

@app.post("/cards/create")
async def create_card(
    request: Request,
    name: str = Form(...),
    display_name: Optional[str] = Form(None, max_length=100),
    language: Optional[str] = Form(None, max_length=30),
    pokedex_id: Optional[str] = Form(None),
    evolution_line_id: Optional[str] = Form(None),
    evolution_line_position: Optional[str] = Form(None, max_length=30),
    condition: Optional[str] = Form(None, max_length=30),
    artist: Optional[str] = Form(None, max_length=100),
    is_ex: bool = Form(False),
    is_big_ex: bool = Form(False),
    is_mega: bool = Form(False),
    is_v: bool = Form(False),
    is_vmax: bool = Form(False),
    is_vstar: bool = Form(False),
    is_delta_species: bool = Form(False),
    is_team_rocket: bool = Form(False),
    is_shiny: bool = Form(False),
    is_radiant: bool = Form(False),
    set_code: Optional[str] = Form(None, max_length=30),
    is_dark: bool = Form(False),
    is_light: bool = Form(False),
    release_year: Optional[str] = Form(None),
    stamp: Optional[str] = Form(None, max_length=50),
    holo_type: Optional[str] = Form(None, max_length=50),
    card_owner_id: Optional[str] = Form(None),
    energy_types: Optional[str] = Form(None),
    extra_text_name: Optional[str] = Form(None, max_length=100),
    rarity: Optional[str] = Form(None),
    hp: Optional[str] = Form(None),
    level: Optional[str] = Form(None),
    origin_region: Optional[str] = Form(None),
    group_id: Optional[str] = Form(None),
    variant: Optional[str] = Form(None),
    collection_name: Optional[str] = Form(None),
    number: Optional[str] = Form(None),
    collection_number: Optional[str] = Form(None),
    quantity: int = Form(1, ge=0),
    value: float = Form(0.0, ge=0),
    extra_data: Optional[str] = Form(None),
    picture: UploadFile = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    pokedex_id = parse_optional_form_int(pokedex_id, "Pokédex ID")
    evolution_line_id = parse_optional_form_int(
        evolution_line_id,
        "Evolution line ID",
    )
    release_year = parse_optional_form_int(release_year, "Release year")
    card_owner_id = parse_optional_form_int(
        card_owner_id,
        "Card owner ID",
        minimum=1,
    )
    rarity = parse_optional_form_int(rarity, "Rarity")
    hp = parse_optional_form_int(hp, "HP")
    level = parse_optional_form_int(level, "Level")
    origin_region = parse_optional_form_int(origin_region, "Origin region")

    try:
        energy_type_ids = parse_energy_types(energy_types)
        normalized_condition = parse_card_condition(condition)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    group = await get_owned_card_group(db, current_user.id, group_id)
    card_set = await get_or_create_card_set(
        db,
        name=collection_name,
        code=set_code,
        language=language,
        release_year=release_year,
    )

    # Handle image upload
    picture_path = None
    if picture and picture.filename:
        # Clean filename
        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{picture.filename}"
        file_path = f"static/uploads/{filename}"
        content = await picture.read()
        try:
            color_value = await run_in_threadpool(calculate_color_value, content)
        except ValueError as error:
            raise HTTPException(
                status_code=415,
                detail="The uploaded image could not be decoded safely.",
            ) from error
        with open(file_path, "wb") as f:
            f.write(content)
        picture_path = f"uploads/{filename}"
    
    # Parse extra_data
    extra_data_dict = {}
    if extra_data:
        try:
            extra_data_dict = json.loads(extra_data)
        except:
            pass
    
    new_card = Card(
        name=name,
        display_name=display_name.strip() or None if display_name else None,
        language=language.strip() or None if language else None,
        pokedex_id=pokedex_id,
        evolution_line_id=evolution_line_id,
        evolution_line_position=(evolution_line_position or "").strip() or None,
        condition=normalized_condition,
        artist=(artist or "").strip() or None,
        is_ex=is_ex,
        is_big_ex=is_big_ex,
        is_mega=is_mega,
        is_v=is_v,
        is_vmax=is_vmax,
        is_vstar=is_vstar,
        is_delta_species=is_delta_species,
        is_team_rocket=is_team_rocket,
        is_shiny=is_shiny,
        is_radiant=is_radiant,
        is_dark=is_dark,
        is_light=is_light,
        stamp=(stamp or "").strip() or None,
        holo_type=(holo_type or "").strip() or None,
        card_owner_id=card_owner_id,
        energy_types=energy_type_ids,
        color_value=color_value if picture_path else None,
        extra_text_name=(extra_text_name or "").strip() or None,
        rarity=rarity,
        hp=hp,
        level=level,
        origin_region=origin_region,
        variant=variant,
        card_set=card_set,
        number=number,
        collection_number=collection_number,
        picture_path=picture_path,
        quantity=quantity,
        value=value,
        extra_data=extra_data_dict,
        owner_id=current_user.id,
        group_id=group.id if group else None
    )
    
    db.add(new_card)
    await db.commit()
    
    destination = f"/cards?group_id={group.id}" if group else "/cards"
    return RedirectResponse(url=destination, status_code=303)

@app.get("/cards/edit/{card_id}", response_class=HTMLResponse)
async def edit_card_page(
    request: Request,
    card_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Card)
        .options(selectinload(Card.card_set))
        .where(Card.id == card_id, Card.owner_id == current_user.id)
    )
    card = result.scalar_one_or_none()
    
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    
    groups = await list_user_card_groups(db, current_user.id)
    return templates.TemplateResponse(
        "edit.html", 
        {
            "request": request,
            "card": card,
            "groups": groups,
            "user": current_user,
            "card_conditions": CARD_CONDITIONS,
            "pokemon_regions": POKEMON_REGIONS,
        }
    )

@app.post("/cards/edit/{card_id}")
async def edit_card(
    request: Request,
    card_id: int,
    name: str = Form(...),
    display_name: Optional[str] = Form(None, max_length=100),
    language: Optional[str] = Form(None, max_length=30),
    pokedex_id: Optional[str] = Form(None),
    evolution_line_id: Optional[str] = Form(None),
    evolution_line_position: Optional[str] = Form(None, max_length=30),
    condition: Optional[str] = Form(None, max_length=30),
    artist: Optional[str] = Form(None, max_length=100),
    is_ex: bool = Form(False),
    is_big_ex: bool = Form(False),
    is_mega: bool = Form(False),
    is_v: bool = Form(False),
    is_vmax: bool = Form(False),
    is_vstar: bool = Form(False),
    is_delta_species: bool = Form(False),
    is_team_rocket: bool = Form(False),
    is_shiny: bool = Form(False),
    is_radiant: bool = Form(False),
    set_code: Optional[str] = Form(None, max_length=30),
    is_dark: bool = Form(False),
    is_light: bool = Form(False),
    release_year: Optional[str] = Form(None),
    stamp: Optional[str] = Form(None, max_length=50),
    holo_type: Optional[str] = Form(None, max_length=50),
    card_owner_id: Optional[str] = Form(None),
    energy_types: Optional[str] = Form(None),
    extra_text_name: Optional[str] = Form(None, max_length=100),
    rarity: Optional[str] = Form(None),
    hp: Optional[str] = Form(None),
    level: Optional[str] = Form(None),
    origin_region: Optional[str] = Form(None),
    group_id: Optional[str] = Form(None),
    variant: Optional[str] = Form(None),
    collection_name: Optional[str] = Form(None),
    number: Optional[str] = Form(None),
    collection_number: Optional[str] = Form(None),
    quantity: int = Form(1, ge=0),
    value: float = Form(0.0, ge=0),
    extra_data: Optional[str] = Form(None),
    picture: UploadFile = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Card)
        .options(selectinload(Card.card_set))
        .where(Card.id == card_id, Card.owner_id == current_user.id)
    )
    card = result.scalar_one_or_none()
    
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    pokedex_id = parse_optional_form_int(pokedex_id, "Pokédex ID")
    evolution_line_id = parse_optional_form_int(
        evolution_line_id,
        "Evolution line ID",
    )
    release_year = parse_optional_form_int(release_year, "Release year")
    card_owner_id = parse_optional_form_int(
        card_owner_id,
        "Card owner ID",
        minimum=1,
    )
    rarity = parse_optional_form_int(rarity, "Rarity")
    hp = parse_optional_form_int(hp, "HP")
    level = parse_optional_form_int(level, "Level")
    origin_region = parse_optional_form_int(origin_region, "Origin region")

    try:
        energy_type_ids = parse_energy_types(energy_types)
        normalized_condition = parse_card_condition(condition)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    group = await get_owned_card_group(db, current_user.id, group_id)
    card_set = await get_or_create_card_set(
        db,
        name=collection_name,
        code=set_code,
        language=language,
        release_year=release_year,
    )

    # Update fields
    card.name = name
    card.display_name = display_name.strip() or None if display_name else None
    card.language = language.strip() or None if language else None
    card.pokedex_id = pokedex_id
    card.evolution_line_id = evolution_line_id
    card.evolution_line_position = (evolution_line_position or "").strip() or None
    card.condition = normalized_condition
    card.artist = (artist or "").strip() or None
    card.is_ex = is_ex
    card.is_big_ex = is_big_ex
    card.is_mega = is_mega
    card.is_v = is_v
    card.is_vmax = is_vmax
    card.is_vstar = is_vstar
    card.is_delta_species = is_delta_species
    card.is_team_rocket = is_team_rocket
    card.is_shiny = is_shiny
    card.is_radiant = is_radiant
    card.is_dark = is_dark
    card.is_light = is_light
    card.stamp = (stamp or "").strip() or None
    card.holo_type = (holo_type or "").strip() or None
    card.card_owner_id = card_owner_id
    card.energy_types = energy_type_ids
    card.extra_text_name = (extra_text_name or "").strip() or None
    card.rarity = rarity
    card.hp = hp
    card.level = level
    card.origin_region = origin_region
    card.group_id = group.id if group else None
    card.variant = variant
    card.card_set = card_set
    card.number = number
    card.collection_number = collection_number
    card.quantity = quantity
    card.value = value
    
    if extra_data:
        try:
            card.extra_data = json.loads(extra_data)
        except:
            pass
    
    # Handle image upload
    if picture and picture.filename:
        content = await picture.read()
        try:
            uploaded_color_value = await run_in_threadpool(
                calculate_color_value,
                content,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=415,
                detail="The uploaded image could not be decoded safely.",
            ) from error

        # Delete old image if exists
        if card.picture_path and os.path.exists(f"static/{card.picture_path}"):
            os.remove(f"static/{card.picture_path}")
        
        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{picture.filename}"
        file_path = f"static/uploads/{filename}"
        with open(file_path, "wb") as f:
            f.write(content)
        card.picture_path = f"uploads/{filename}"
        card.color_value = uploaded_color_value
    
    card.updated_at = datetime.utcnow()
    await db.commit()

    accept_header = getattr(request, "headers", {}).get("accept", "").lower()
    if "application/json" in accept_header:
        return {
            "id": card.id,
            "name": card.name,
            "display_name": card.display_name,
            "language": card.language,
            "variant": card.variant,
            "collection_name": card.card_set.name if card.card_set else None,
            "set_code": card.card_set.code if card.card_set else None,
            "release_year": (
                card.card_set.release_year if card.card_set else None
            ),
            "number": card.number,
            "collection_number": card.collection_number,
            "quantity": card.quantity,
            "value": card.value,
            "condition": card.condition,
            "color_value": card.color_value,
            "picture_path": card.picture_path,
            "has_image": bool(
                card.picture_path
                and os.path.exists(f"static/{card.picture_path}")
            ),
            "group": (
                {
                    "id": group.id,
                    "name": group.name,
                    "color": group.color,
                    "text_color": CARD_GROUP_TEXT_COLORS.get(
                        group.color,
                        "#FFFFFF",
                    ),
                }
                if group
                else None
            ),
        }
    
    return RedirectResponse(url=f"/cards/{card_id}", status_code=303)

@app.get("/cards/{card_id}", response_class=HTMLResponse)
async def card_detail_page(
    request: Request,
    card_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Card).options(
            selectinload(Card.group),
            selectinload(Card.card_set),
        ).where(
            Card.id == card_id,
            Card.owner_id == current_user.id,
        )
    )
    card = result.scalar_one_or_none()
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    return templates.TemplateResponse(
        "card_detail.html",
        {
            "request": request,
            "user": current_user,
            "card": card,
            "pokemon_region_names": POKEMON_REGION_NAMES,
            "has_image": bool(
                card.picture_path
                and os.path.exists(f"static/{card.picture_path}")
            ),
        },
    )


@app.patch("/api/cards/{card_id}/quantity")
async def update_card_quantity(
    card_id: int,
    update: CardQuantityUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await persist_card_quantity(
        db,
        card_id,
        current_user.id,
        update.quantity,
    )


@app.patch("/api/cards/{card_id}/value")
async def update_card_value(
    card_id: int,
    update: CardValueUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await persist_card_value(
        db,
        card_id,
        current_user.id,
        update.value,
    )

@app.post("/cards/delete/{card_id}")
async def delete_card(
    card_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify ownership
    result = await db.execute(
        select(Card).where(Card.id == card_id, Card.owner_id == current_user.id)
    )
    card = result.scalar_one_or_none()
    
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    
    # Delete image if exists
    if card.picture_path and os.path.exists(f"static/{card.picture_path}"):
        os.remove(f"static/{card.picture_path}")
    
    await db.delete(card)
    await db.commit()

    if "application/json" in request.headers.get("accept", "").lower():
        return {"deleted_id": card_id}

    return RedirectResponse(url="/cards", status_code=303)

@app.post("/cards/delete-selected")
async def delete_selected_cards(
    selected_ids: str = Form(...),
    group_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        card_ids = {int(value) for value in selected_ids.split(",") if value.strip()}
    except ValueError as error:
        raise HTTPException(status_code=422, detail="Invalid selected card IDs.") from error
    if not card_ids:
        raise HTTPException(status_code=422, detail="Select at least one card to delete.")

    group = await get_owned_card_group(db, current_user.id, group_id)
    result = await db.execute(
        select(Card).where(
            Card.id.in_(card_ids),
            Card.owner_id == current_user.id,
        )
    )
    cards = result.scalars().all()
    if len(cards) != len(card_ids):
        raise HTTPException(status_code=404, detail="One or more cards were not found.")

    for card in cards:
        if card.picture_path and os.path.exists(f"static/{card.picture_path}"):
            os.remove(f"static/{card.picture_path}")
        await db.delete(card)
    await db.commit()

    destination = f"/cards?group_id={group.id}" if group else "/cards"
    return RedirectResponse(url=destination, status_code=303)


# app/main.py - Add these routes

@app.get("/register-admin", response_class=HTMLResponse)
async def register_admin_page(request: Request):
    """Show admin registration form"""
    return templates.TemplateResponse(
        "register_admin.html", 
        {"request": request}
    )

@app.post("/register-admin")
async def register_admin(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    admin_secret: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    """Create a new admin user"""
    # Check if admin secret matches
    ADMIN_SECRET = os.getenv("ADMIN_SETUP_KEY", "change-me-in-production")
    
    if admin_secret != ADMIN_SECRET:
        return templates.TemplateResponse(
            "register_admin.html", 
            {
                "request": request, 
                "error": "Invalid admin secret key"
            }
        )
    
    # Check if username already exists
    result = await db.execute(select(User).where(User.username == username))
    if result.scalar_one_or_none():
        return templates.TemplateResponse(
            "register_admin.html", 
            {
                "request": request, 
                "error": "Username already exists"
            }
        )
    
    # Create admin user
    new_user = User(
        username=username,
        password_hash=hash_password(password),
        is_admin=True
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    # Log them in immediately
    response = RedirectResponse(url="/home", status_code=303)
    response.set_cookie(key="user_id", value=str(new_user.id))
    return response
