# app/main.py (excerpt showing the relevant parts)
from fastapi import APIRouter, FastAPI, Request, Form, UploadFile, File, Depends, HTTPException, Response
from fastapi.responses import (
    HTMLResponse,
    RedirectResponse,
    StreamingResponse,
)
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, PositiveInt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, inspect, func, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import defer, load_only, selectinload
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
from app.database import engine, get_db
from app.models import (
    AdminUser,
    Card,
    CardGroup,
    card_group_association,
    CardSet,
    EnergyCard,
    PokemonCard,
    Pokemon,
    TrainerCard,
    User,
)
from app.pokedex import (
    POKEDEX_BY_ID,
    POKEMON_NAME_OPTIONS,
    pokemon_ids_in_name,
)
from app.pokemon_regions import (
    POKEDEX_GENERATION_BY_ID,
    POKEDEX_GENERATION_RANGES,
    POKEMON_REGION_FILTER_OPTIONS,
    origin_region_for_card,
    origin_region_name_for_card,
)
from app.card_updates import (
    BulkCardUpdate,
    CardNameUpdate,
    CardQuantityUpdate,
    CardValueUpdate,
    persist_bulk_card_update,
    persist_card_display_name,
    persist_card_name,
    persist_card_quantity,
    persist_card_value,
)
from app.card_form import (  # noqa: F401 - re-exported for existing callers/tests
    build_shared_card_fields,
    clean_optional_form_text,
    parse_card_form_values,
    parse_energies_provided,
    parse_form_float,
    parse_optional_form_int,
)
from app.artists import CARD_ARTISTS
from app.card_metadata import (
    CARD_CONDITIONS,
    POKEMON_ENERGY_TYPES,
    calculate_color_value,
    order_cards_by_color_proximity,
)
from app.auth import (
    authenticate_user,
    clear_session_cookie,
    get_current_admin_user,
    get_current_user,
    hash_password,
    set_session_cookie,
    verify_password,
)
from app.admin import get_admin_base_url, setup_admin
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
    parse_card_filename,
)
from app.profile_utils import normalize_social_handle, profile_image_extension
from app.grid_renderer import GridCard, GridTooLargeError, create_card_grid
from app.grid_styles import GridStyle
from app.set_images import set_image_paths, set_image_urls

app = FastAPI(title="TCG Collection Manager")
cards_router = APIRouter(tags=["cards"])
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
CARD_LANGUAGES = (
    {"code": "pt-BR", "name": "Português (Brasil)"},
    {"code": "en", "name": "English"},
    {"code": "es", "name": "Español"},
    {"code": "ja", "name": "日本語"},
    {"code": "fr", "name": "Français"},
    {"code": "ko", "name": "한국어"},
    {"code": "zh", "name": "中文"},
    {"code": "de", "name": "Deutsch"},
    {"code": "it", "name": "Italiano"},
)
CARD_LANGUAGE_CODES = {language["code"] for language in CARD_LANGUAGES}
CARD_LANGUAGE_FLAGS = {
    "pt-br": "/static/template-imgs/flags/pt-br.png",
    "portuguese": "/static/template-imgs/flags/pt-br.png",
    "português (brasil)": "/static/template-imgs/flags/pt-br.png",
    "en": "/static/template-imgs/flags/en-us.png",
    "en-us": "/static/template-imgs/flags/en-us.png",
    "english": "/static/template-imgs/flags/en-us.png",
    "ja": "/static/template-imgs/flags/jp.png",
    "jp": "/static/template-imgs/flags/jp.png",
    "japanese": "/static/template-imgs/flags/jp.png",
    "日本語": "/static/template-imgs/flags/jp.png",
    "fr": "/static/template-imgs/flags/fr.png",
    "french": "/static/template-imgs/flags/fr.png",
    "français": "/static/template-imgs/flags/fr.png",
    "de": "/static/template-imgs/flags/de.png",
    "german": "/static/template-imgs/flags/de.png",
    "deutsch": "/static/template-imgs/flags/de.png",
    "it": "/static/template-imgs/flags/it.png",
    "italian": "/static/template-imgs/flags/it.png",
    "italiano": "/static/template-imgs/flags/it.png",
}
CARD_LANGUAGE_FLAG_EMOJIS = {
    "es": "🇪🇸",
    "spanish": "🇪🇸",
    "español": "🇪🇸",
    "ko": "🇰🇷",
    "korean": "🇰🇷",
    "한국어": "🇰🇷",
    "zh": "🇨🇳",
    "chinese": "🇨🇳",
    "中文": "🇨🇳",
}
CARD_TYPE_CLASSES = {
    "pokemon": PokemonCard,
    "trainer": TrainerCard,
    "energy": EnergyCard,
}
CARD_TYPES = (
    {"code": "pokemon", "name": "Pokémon"},
    {"code": "trainer", "name": "Trainer"},
    {"code": "energy", "name": "Energy"},
)
CARD_RARITIES = (
    "Common",
    "Uncommon",
    "Rare",
    "Ultra rare",
    "3 stars",
    "2 stars",
)
# Static files
os.makedirs("static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["admin_base_url"] = get_admin_base_url()
templates.env.globals["set_image_urls"] = set_image_urls
CARD_SET_CATALOG_PATH = (
    Path(__file__).resolve().parent / "data" / "sets" / "en.json"
)


class CardGridRequest(BaseModel):
    card_ids: List[PositiveInt] = Field(min_length=26, max_length=10_000)
    group_id: Optional[PositiveInt] = None
    description: str = Field(default="", max_length=300)
    grid_style: GridStyle = GridStyle.SANDY_GROUP


class CardImageBatchRequest(BaseModel):
    card_ids: List[PositiveInt] = Field(min_length=1, max_length=25)


# Setup admin - wrap in try/except for safety
try:
    setup_admin(app)
    print("✓ Admin panel mounted (see ADMIN_PATH)")
except Exception as e:
    print(f"⚠️ Admin setup failed: {e}")
    print("Continuing without admin panel...")


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        def require_alembic_schema(sync_conn):
            if not inspect(sync_conn).has_table("alembic_version"):
                raise RuntimeError(
                    "Database schema is not managed by Alembic yet. "
                    "Run `alembic upgrade head` before starting the app."
                )

        await conn.run_sync(require_alembic_schema)
        await conn.run_sync(seed_pokemon_catalog)
        await conn.run_sync(seed_card_set_catalog)
        await conn.run_sync(seed_default_admin)

# ====== AUTH ROUTES ======

@app.get("/")
async def root():
    return RedirectResponse(url="/login", status_code=303)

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
    set_session_cookie(response, user.id)
    return response

@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/login")
    clear_session_cookie(response)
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
    set_session_cookie(response, new_user.id)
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

def get_card_front_image(card) -> Optional[str]:
    return getattr(card, "front_img", None) or getattr(card, "picture_path", None)


def set_card_front_image(card, path: Optional[str]) -> None:
    if hasattr(card, "front_img") or not hasattr(card, "picture_path"):
        card.front_img = path
    if hasattr(card, "picture_path"):
        card.picture_path = path


def get_card_image_paths(card) -> List[str]:
    paths: List[str] = []
    candidates = [
        get_card_front_image(card),
        getattr(card, "back_img", None),
        *(list(getattr(card, "gallery", None) or [])),
    ]
    for path in candidates:
        if isinstance(path, str) and path.strip() and path not in paths:
            paths.append(path)
    return paths


async def list_user_card_groups(db: AsyncSession, user_id: int):
    result = await db.execute(
        select(CardGroup)
        .where(CardGroup.owner_id == user_id)
        .order_by(CardGroup.name)
    )
    return result.scalars().all()


async def list_card_sets(db: AsyncSession) -> list[CardSet]:
    result = await db.execute(
        select(CardSet).order_by(CardSet.name, CardSet.code, CardSet.language)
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


async def get_owned_card_groups(
    db: AsyncSession,
    user_id: str,
    group_ids: Optional[List[str]],
    legacy_group_id: Optional[str] = None,
) -> list[CardGroup]:
    normalized_ids: list[int] = []
    provided_ids = group_ids if isinstance(group_ids, (list, tuple)) else []
    for raw_id in [*provided_ids, legacy_group_id]:
        if isinstance(raw_id, int):
            raw_id = str(raw_id)
        if not isinstance(raw_id, str) or not raw_id.strip():
            continue
        try:
            group_id = int(raw_id)
        except ValueError as error:
            raise HTTPException(status_code=422, detail="Invalid card group.") from error
        if group_id not in normalized_ids:
            normalized_ids.append(group_id)
    if not normalized_ids:
        return []

    result = await db.execute(
        select(CardGroup).where(
            CardGroup.id.in_(normalized_ids),
            CardGroup.owner_id == user_id,
        )
    )
    groups_by_id = {group.id: group for group in result.scalars().all()}
    if len(groups_by_id) != len(normalized_ids):
        raise HTTPException(status_code=422, detail="Invalid card group.")
    return [groups_by_id[group_id] for group_id in normalized_ids]


def seed_pokemon_catalog(sync_conn) -> None:
    pokemon_table = Pokemon.__table__
    existing_ids = set(
        sync_conn.execute(select(pokemon_table.c.pokedex_id)).scalars()
    )
    new_pokemon = [
        {
            "pokedex_id": pokedex_id,
            "name": name,
            "name_en": name,
            "origin_region": POKEDEX_GENERATION_BY_ID.get(pokedex_id),
        }
        for pokedex_id, name in POKEDEX_BY_ID.items()
        if pokedex_id not in existing_ids
    ]
    if new_pokemon:
        sync_conn.execute(pokemon_table.insert(), new_pokemon)

    for first_id, last_id, generation in POKEDEX_GENERATION_RANGES:
        sync_conn.execute(
            pokemon_table.update()
            .where(
                pokemon_table.c.pokedex_id.between(first_id, last_id),
                pokemon_table.c.origin_region.is_(None),
            )
            .values(origin_region=generation)
        )


def seed_card_set_catalog(sync_conn) -> None:
    if not CARD_SET_CATALOG_PATH.is_file():
        return

    catalog = json.loads(CARD_SET_CATALOG_PATH.read_text(encoding="utf-8"))
    if not isinstance(catalog, list):
        raise ValueError("The English Pokémon TCG set catalog must be a JSON list.")

    card_sets = CardSet.__table__
    existing_ids = {
        row.code: row.id
        for row in sync_conn.execute(
            select(card_sets.c.id, card_sets.c.code).where(
                card_sets.c.language == "en"
            )
        )
        if row.code
    }

    for entry in catalog:
        if not isinstance(entry, dict):
            continue
        code = entry.get("id")
        name = entry.get("name")
        if not isinstance(code, str) or not code.strip():
            continue
        if not isinstance(name, str) or not name.strip():
            continue

        release_date = entry.get("releaseDate")
        release_year = None
        if isinstance(release_date, str) and len(release_date) >= 4:
            try:
                release_year = int(release_date[:4])
            except ValueError:
                release_year = None

        values = {
            "name": name.strip(),
            "code": code.strip(),
            "language": "en",
            "display_card_total": entry.get("printedTotal"),
            "real_card_total": entry.get("total"),
            "release_year": release_year,
            "series": entry.get("series"),
            "legalities": entry.get("legalities"),
            "ptcgo_code": entry.get("ptcgoCode"),
            "release_date": release_date,
            "source_updated_at": entry.get("updatedAt"),
            "images": entry.get("images"),
        }
        existing_id = existing_ids.get(values["code"])
        if existing_id is None:
            values["list_of_images"] = []
            sync_conn.execute(card_sets.insert().values(**values))
        else:
            sync_conn.execute(
                card_sets.update()
                .where(card_sets.c.id == existing_id)
                .values(**values)
            )


def seed_default_admin(sync_conn) -> None:
    username = (os.getenv("DEFAULT_ADMIN_USERNAME") or "").strip()
    password = os.getenv("DEFAULT_ADMIN_PASSWORD") or ""
    if not username or not password:
        return

    users = User.__table__
    existing = sync_conn.execute(
        select(users).where(users.c.username == username)
    ).mappings().first()

    admin_values = {
        "is_admin": True,
        "user_type": "admin",
        "is_superuser": True,
    }
    if existing is None:
        sync_conn.execute(
            users.insert().values(
                username=username,
                password_hash=hash_password(password),
                **admin_values,
            )
        )
        logger.info("Created default admin user %s", username)
        return

    if not verify_password(password, existing["password_hash"]):
        admin_values["password_hash"] = hash_password(password)
    sync_conn.execute(
        users.update().where(users.c.id == existing["id"]).values(**admin_values)
    )
    logger.info("Ensured default admin user %s", username)


def parse_card_type(value: object) -> str:
    if not isinstance(value, str) or value not in CARD_TYPE_CLASSES:
        raise HTTPException(status_code=422, detail="Choose a valid card type.")
    return value


def parse_bulk_card_types(
    values: Optional[List[str]],
    count: int,
) -> List[str]:
    if not isinstance(values, (list, tuple)):
        return ["pokemon"] * count
    if len(values) != count:
        raise HTTPException(
            status_code=422,
            detail="Each image must have a matching card type.",
        )
    return [
        parse_card_type(value.strip())
        if isinstance(value, str) and value.strip()
        else "pokemon"
        for value in values
    ]


def parse_bulk_card_names(
    values: Optional[List[str]],
    count: int,
) -> List[Optional[str]]:
    if not isinstance(values, (list, tuple)):
        return [None] * count
    if len(values) != count:
        raise HTTPException(
            status_code=422,
            detail="Each image must have a matching card name.",
        )
    names = []
    for value in values:
        normalized = value.strip() if isinstance(value, str) else ""
        if not normalized:
            names.append(None)
            continue
        if len(normalized) > 100:
            raise HTTPException(
                status_code=422,
                detail="Card names must be 100 characters or fewer.",
            )
        names.append(normalized)
    return names


async def get_or_create_card_set(
    db: AsyncSession,
    *,
    name: Optional[str],
    code: Optional[str],
    language: Optional[str],
    release_year: Optional[int],
    total_number: Optional[int] = None,
    real_total_number: Optional[int] = None,
) -> Optional[CardSet]:
    provided_name = (name or "").strip()
    set_code = (code or "").strip() or None
    set_language = (language or "").strip() or None
    if not provided_name and not set_code:
        return None
    set_name = provided_name or set_code or ""

    card_set = None
    if set_code:
        if provided_name:
            result = await db.execute(
                select(CardSet)
                .where(
                    CardSet.ptcgo_code == set_code,
                    CardSet.name == provided_name,
                )
                .limit(1)
            )
            card_set = result.scalar_one_or_none()
            if card_set is None:
                result = await db.execute(
                    select(CardSet)
                    .where(
                        CardSet.code == set_code,
                        CardSet.name == provided_name,
                    )
                    .limit(1)
                )
                card_set = result.scalar_one_or_none()

        if card_set is None:
            result = await db.execute(
                select(CardSet).where(CardSet.ptcgo_code == set_code).limit(1)
            )
            card_set = result.scalar_one_or_none()
        if card_set is None:
            result = await db.execute(
                select(CardSet).where(CardSet.code == set_code).limit(1)
            )
            card_set = result.scalar_one_or_none()

    if card_set is None and provided_name and set_language:
        result = await db.execute(
            select(CardSet)
            .where(
                CardSet.name == provided_name,
                CardSet.language == set_language,
            )
            .limit(1)
        )
        card_set = result.scalar_one_or_none()

    if card_set is None and provided_name:
        result = await db.execute(
            select(CardSet).where(CardSet.name == provided_name).limit(1)
        )
        card_set = result.scalar_one_or_none()
    if card_set is None:
        card_set = CardSet(
            name=set_name,
            code=set_code,
            language=set_language,
            release_year=release_year,
            total_number=total_number,
            real_total_number=real_total_number,
            list_of_images=[],
        )
        db.add(card_set)
        await db.flush()
    else:
        if provided_name:
            card_set.name = provided_name
        if release_year is not None:
            card_set.release_year = release_year
        if total_number is not None:
            card_set.total_number = total_number
        if real_total_number is not None:
            card_set.real_total_number = real_total_number
        if card_set.list_of_images is None:
            card_set.list_of_images = []
    return card_set


async def pokemon_for_card_name(
    db: AsyncSession,
    card_name: str,
) -> list[Pokemon]:
    pokedex_ids = pokemon_ids_in_name(card_name)
    if not pokedex_ids:
        return []

    result = await db.execute(
        select(Pokemon).where(Pokemon.pokedex_id.in_(pokedex_ids))
    )
    pokemons_by_id = {
        pokemon.pokedex_id: pokemon for pokemon in result.scalars()
    }
    return [
        pokemons_by_id[pokedex_id]
        for pokedex_id in pokedex_ids
        if pokedex_id in pokemons_by_id
    ]


def _pokedex_id_for_card(card: object) -> Optional[int]:
    if getattr(card, "card_type", "pokemon") != "pokemon":
        return None
    associated_ids = [
        pokemon.pokedex_id
        for pokemon in (getattr(card, "pokemons_in_art", None) or [])
        if getattr(pokemon, "pokedex_id", None) is not None
    ]
    if associated_ids:
        return min(associated_ids)
    name_ids = pokemon_ids_in_name(getattr(card, "name", "") or "")
    return min(name_ids) if name_ids else None


def order_cards_by_pokedex(
    cards: List[object],
    descending: bool = False,
) -> List[object]:
    with_pokedex_id = []
    without_pokedex_id = []
    for card in cards:
        pokedex_id = _pokedex_id_for_card(card)
        if pokedex_id is None:
            without_pokedex_id.append(card)
        else:
            with_pokedex_id.append((pokedex_id, card))

    def name_key(card: object) -> str:
        return getattr(card, "name", "") or ""

    with_pokedex_id.sort(key=lambda entry: name_key(entry[1]))
    with_pokedex_id.sort(key=lambda entry: entry[0], reverse=descending)
    without_pokedex_id.sort(key=name_key)
    return [card for _, card in with_pokedex_id] + without_pokedex_id


@cards_router.get("/cards", response_class=HTMLResponse)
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
    if sort_by not in {*sort_columns, "color", "pokedex"}:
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
        .options(
            selectinload(Card.group),
            selectinload(Card.card_set),
            selectinload(Card.pokemons_in_art),
            defer(Card.front_img),
            defer(Card.back_img),
            defer(Card.gallery),
        )
        .where(Card.owner_id == current_user.id)
    )
    if selected_group is not None:
        card_query = card_query.where(Card.group_id == selected_group.id)
    elif show_ungrouped:
        card_query = card_query.where(Card.group_id.is_(None))
    if sort_by == "collection":
        card_query = card_query.outerjoin(Card.card_set)

    if sort_by in {"color", "pokedex"}:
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
    elif sort_by == "pokedex":
        cards = order_cards_by_pokedex(cards, sort_order == "desc")
    
    for card in cards:
        card.origin_region_name = origin_region_name_for_card(
            card_type=card.card_type,
            name=card.name,
            extra_name_text=card.extra_name_text,
            pokemons=card.pokemons_in_art,
        )
        card.pokedex_sort_id = _pokedex_id_for_card(card)
    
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
            "card_types": CARD_TYPES,
            "card_conditions": CARD_CONDITIONS,
            "pokemon_region_options": POKEMON_REGION_FILTER_OPTIONS,
            "pokemon_energy_types": POKEMON_ENERGY_TYPES,
            "card_language_flags": CARD_LANGUAGE_FLAGS,
            "card_language_flag_emojis": CARD_LANGUAGE_FLAG_EMOJIS,
        }
    )


@cards_router.post("/api/cards/images")
async def load_card_image_batches(
    payload: CardImageBatchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if len(set(payload.card_ids)) != len(payload.card_ids):
        raise HTTPException(
            status_code=422,
            detail="Card IDs in an image batch must be unique.",
        )

    result = await db.execute(
        select(Card)
        .options(
            load_only(
                Card.id,
                Card.front_img,
                Card.back_img,
                Card.gallery,
            )
        )
        .where(
            Card.owner_id == current_user.id,
            Card.id.in_(payload.card_ids),
        )
    )
    cards = result.scalars().all()
    return {
        "images": {
            str(card.id): get_card_image_items(card)
            for card in cards
        }
    }


@cards_router.post("/cards/groups")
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

@cards_router.get("/cards/groups", response_class=HTMLResponse)
async def card_groups_page(
    request: Request,
    updated: bool = False,
    deleted: bool = False,
    group_edit_error: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    groups = await list_user_card_groups(db, current_user.id)
    return templates.TemplateResponse(
        "groups.html",
        {
            "request": request,
            "user": current_user,
            "groups": groups,
            "group_colors": CARD_GROUP_COLORS,
            "group_color_text": CARD_GROUP_TEXT_COLORS,
            "updated": updated,
            "deleted": deleted,
            "group_edit_error": group_edit_error,
        },
    )

@cards_router.post("/cards/groups/{group_id}/edit")
async def edit_card_group(
    group_id: int,
    group_name: str = Form(...),
    description: Optional[str] = Form(None),
    color: str = Form(...),
    return_to_group_list: bool = Form(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    group = await get_owned_card_group(db, current_user.id, str(group_id))
    group_name = group_name.strip()
    description = description.strip() if description else None
    edit_url = (
        "/cards/groups"
        if return_to_group_list
        else f"/cards?group_id={group.id}&edit_group=true"
    )
    error_parameter = "group_edit_error"

    if not group_name or len(group_name) > 50:
        separator = "&" if "?" in edit_url else "?"
        return RedirectResponse(f"{edit_url}{separator}{error_parameter}=invalid", status_code=303)
    if description and len(description) > 300:
        separator = "&" if "?" in edit_url else "?"
        return RedirectResponse(f"{edit_url}{separator}{error_parameter}=description", status_code=303)
    if color not in CARD_GROUP_COLOR_VALUES:
        separator = "&" if "?" in edit_url else "?"
        return RedirectResponse(f"{edit_url}{separator}{error_parameter}=color", status_code=303)

    duplicate = await db.execute(
        select(CardGroup.id).where(
            CardGroup.owner_id == current_user.id,
            CardGroup.name == group_name,
            CardGroup.id != group.id,
        )
    )
    if duplicate.scalar_one_or_none() is not None:
        separator = "&" if "?" in edit_url else "?"
        return RedirectResponse(f"{edit_url}{separator}{error_parameter}=duplicate", status_code=303)

    group.name = group_name
    group.description = description or None
    group.color = color
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        separator = "&" if "?" in edit_url else "?"
        return RedirectResponse(f"{edit_url}{separator}{error_parameter}=duplicate", status_code=303)

    return RedirectResponse(
        "/cards/groups?updated=true"
        if return_to_group_list
        else f"/cards?group_id={group.id}&group_updated=true",
        status_code=303
    )


@cards_router.post("/cards/groups/{group_id}/delete")
async def delete_card_group(
    group_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    group = await get_owned_card_group(db, current_user.id, str(group_id))
    await db.execute(
        Card.__table__.update()
        .where(Card.__table__.c.group_id == group.id)
        .values(group_id=None)
    )
    await db.execute(
        delete(card_group_association).where(
            card_group_association.c.group_id == group.id
        )
    )
    await db.delete(group)
    await db.commit()
    return RedirectResponse("/cards/groups?deleted=true", status_code=303)


@cards_router.post("/cards/add-to-group")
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
        select(Card)
        .options(selectinload(Card.groups))
        .where(
            Card.id.in_(card_ids),
            Card.owner_id == current_user.id,
        )
    )
    cards = result.scalars().all()
    if len(cards) != len(card_ids):
        raise HTTPException(status_code=404, detail="One or more cards were not found.")

    for card in cards:
        card.group_id = group.id
        memberships = getattr(card, "groups", None)
        if memberships is not None and group not in memberships:
            memberships.append(group)
    await db.commit()

    return {
        "group_id": group.id,
        "group_name": group.name,
        "group_color": group.color,
        "group_text_color": CARD_GROUP_TEXT_COLORS.get(group.color, "#1f2937"),
        "count": len(cards),
    }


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


def get_card_image_items(card: Card) -> list[dict[str, str]]:
    front_image = get_card_front_image(card)
    back_image = getattr(card, "back_img", None)
    gallery_images = list(getattr(card, "gallery", None) or [])
    candidates = [
        ("Front", "front", "front", front_image),
        ("Back", "back", "back", back_image),
        *[
            (f"Gallery {index + 1}", "gallery", f"gallery:{index}", path)
            for index, path in enumerate(gallery_images)
        ],
    ]
    image_items = []
    for label, kind, slot, path in candidates:
        if not isinstance(path, str) or not path:
            continue
        if _resolve_grid_asset_path(path) is None:
            continue
        image_items.append({
            "label": label,
            "kind": kind,
            "slot": slot,
            "path": path,
            "src": f"/static/{path}",
        })
    return image_items


def _stream_grid_file(output_file: BinaryIO) -> Iterator[bytes]:
    try:
        while chunk := output_file.read(1024 * 1024):
            yield chunk
    finally:
        output_file.close()


@cards_router.post("/api/cards/grid")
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
            select(Card)
            .options(selectinload(Card.card_set))
            .where(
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

    def card_number_for_grid(card: Card) -> Optional[str]:
        number_in_set = getattr(card, "number", None)
        if number_in_set is None:
            return None
        card_set = getattr(card, "card_set", None)
        display_total = getattr(card_set, "display_card_total", None)
        if display_total is not None:
            return f"{number_in_set}/{display_total}"
        return str(number_in_set)

    def set_logo_for_grid(card: Card) -> Optional[Path]:
        card_set = getattr(card, "card_set", None)
        if card_set is None:
            return None
        image_paths = set_image_paths(card_set.name)
        return image_paths["logo"] or image_paths["icon"]

    grid_cards = [
        GridCard(
            name=getattr(card, "display_name", None) or card.name,
            quantity=card.quantity if card.quantity is not None else 0,
            image_path=_resolve_grid_asset_path(get_card_front_image(card)),
            has_image=bool(get_card_front_image(card)),
            condition=card.condition,
            price=getattr(card, "value", None),
            number=card_number_for_grid(card),
            language=getattr(card, "language", None),
            set_logo_path=set_logo_for_grid(card),
            holo_type=getattr(card, "holo_type", None),
            holo_pattern=getattr(card, "holo_pattern", None),
        )
        for card in cards
    ]
    try:
        rendered = await run_in_threadpool(
            create_card_grid,
            grid_cards,
            description=payload.description.strip(),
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
            grid_style=payload.grid_style.value,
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

@cards_router.get("/cards/create", response_class=HTMLResponse)
async def create_card_page(
    request: Request,
    group_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    groups = await list_user_card_groups(db, current_user.id)
    card_sets = await list_card_sets(db)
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
            "card_sets": card_sets,
            "selected_group": selected_group,
            "card_conditions": CARD_CONDITIONS,
            "card_languages": CARD_LANGUAGES,
            "card_language_codes": CARD_LANGUAGE_CODES,
            "card_language_flags": CARD_LANGUAGE_FLAGS,
            "card_language_flag_emojis": CARD_LANGUAGE_FLAG_EMOJIS,
            "card_rarities": CARD_RARITIES,
            "card_artists": CARD_ARTISTS,
            "card_types": CARD_TYPES,
            "pokemon_energy_types": POKEMON_ENERGY_TYPES,
            "pokemon_names": POKEMON_NAME_OPTIONS,
        }
    )

@app.get("/cards/add-images", response_class=HTMLResponse)
async def add_images_page(
    request: Request,
    group_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    selected_group = await get_owned_card_group(db, current_user.id, group_id)
    destination = "/cards/crop_card"
    if selected_group:
        destination += f"?group_id={selected_group.id}"
    return RedirectResponse(url=destination, status_code=303)

@app.post("/cards/add-images")
async def add_cards_from_images(
    pictures: List[UploadFile] = File(...),
    card_types: Optional[List[str]] = Form(None),
    group_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    selected_card_types = parse_bulk_card_types(card_types, len(pictures))
    group = await get_owned_card_group(db, current_user.id, group_id)
    written_paths = []
    added_count = 0
    ignored_count = 0
    os.makedirs("static/uploads", exist_ok=True)

    try:
        for picture, selected_card_type in zip(pictures, selected_card_types):
            metadata = parse_card_filename(picture.filename or "")
            try:
                name = card_name_from_filename(picture.filename or "")
            except ValueError:
                ignored_count += 1
                continue
            if metadata is not None:
                name = metadata.name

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

            card_values = {
                "name": name,
                "front_img": f"uploads/{filename}",
                "color_value": color_value,
                "owner_id": current_user.id,
                "group_id": group.id if group else None,
                "groups": [group] if group else [],
                "pokemons_in_art": (
                    await pokemon_for_card_name(db, name)
                    if selected_card_type == "pokemon"
                    else []
                ),
            }
            if metadata is not None and metadata.number is not None:
                card_values["number"] = metadata.number
            if metadata is not None and metadata.price is not None:
                card_values["value"] = float(metadata.price)
            db.add(CARD_TYPE_CLASSES[selected_card_type](**card_values))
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
    image_path: Optional[str] = None,
    image_slot: Optional[str] = None,
    group_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    selected_group = await get_owned_card_group(db, current_user.id, group_id)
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
        crop_image = image_path or get_card_front_image(crop_card)
        selected_image = next(
            (
                item
                for item in get_card_image_items(crop_card)
                if item["path"] == crop_image
                and (image_slot is None or item["slot"] == image_slot)
            ),
            None,
        )
        if selected_image is None:
            raise HTTPException(status_code=404, detail="Card image not found")
        crop_image = selected_image["path"]
        crop_image_slot = selected_image["slot"]

    return templates.TemplateResponse(
        "crop_cards.html",
        {
            "request": request,
            "user": current_user,
            "crop_card": crop_card,
            "crop_image": crop_image if crop_card else None,
            "crop_image_slot": crop_image_slot if crop_card else None,
            "selected_group": selected_group,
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
    card_names: Optional[List[str]] = Form(None),
    card_types: Optional[List[str]] = Form(None),
    group_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    selected_card_names = parse_bulk_card_names(card_names, len(pictures))
    selected_card_types = parse_bulk_card_types(card_types, len(pictures))
    group = await get_owned_card_group(db, current_user.id, group_id)
    uploads = await read_crop_image_uploads(names, pictures)
    cards = []
    written_paths = []
    os.makedirs("static/uploads", exist_ok=True)

    try:
        for (
            (name, content, extension),
            raw_name,
            card_name_override,
            selected_card_type,
        ) in zip(
            uploads,
            names,
            selected_card_names,
            selected_card_types,
        ):
            metadata = parse_card_filename(raw_name)
            card_name = (
                card_name_override
                or (metadata.name if metadata is not None else name)
            )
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
            card_values = {
                "name": card_name,
                "front_img": f"uploads/{filename}",
                "color_value": color_value,
                "owner_id": current_user.id,
                "group_id": group.id if group else None,
                "groups": [group] if group else [],
                "pokemons_in_art": (
                    await pokemon_for_card_name(db, card_name)
                    if selected_card_type == "pokemon"
                    else []
                ),
            }
            if metadata is not None and metadata.number is not None:
                card_values["number"] = metadata.number
            if metadata is not None and metadata.price is not None:
                card_values["value"] = float(metadata.price)
            cards.append(CARD_TYPE_CLASSES[selected_card_type](**card_values))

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
            {"id": card.id, "name": card.name, "card_type": card.card_type}
            for card in cards
        ]
    }


@app.put("/api/cards/{card_id}/image")
async def update_card_image(
    card_id: int,
    picture: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    image_slot: str = Form("front"),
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
    selected_image = next(
        (
            item
            for item in get_card_image_items(card)
            if item["slot"] == image_slot
        ),
        None,
    )
    if selected_image is None and image_slot == "front":
        selected_image = {
            "path": get_card_front_image(card),
            "slot": "front",
        }
    if selected_image is None:
        raise HTTPException(status_code=404, detail="Card image slot not found")

    try:
        color_value = await run_in_threadpool(calculate_color_value, content)
    except ValueError as error:
        raise HTTPException(
            status_code=415,
            detail="The uploaded image could not be decoded safely.",
        ) from error

    old_image_path = _resolve_grid_asset_path(selected_image["path"])
    filename = f"{uuid.uuid4().hex}.jpg"
    file_path = os.path.join("static", "uploads", filename)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    try:
        with open(file_path, "wb") as image_file:
            image_file.write(content)
        new_image_path = f"uploads/{filename}"
        if image_slot == "front":
            set_card_front_image(card, new_image_path)
            card.color_value = color_value
        elif image_slot == "back":
            card.back_img = new_image_path
        else:
            gallery_index = int(image_slot.removeprefix("gallery:"))
            updated_gallery = list(getattr(card, "gallery", None) or [])
            updated_gallery[gallery_index] = new_image_path
            card.gallery = updated_gallery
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

    if (
        old_image_path is not None
        and selected_image["path"] not in get_card_image_paths(card)
    ):
        try:
            old_image_path.unlink()
        except OSError:
            logger.exception("Could not remove replaced card image %s", old_image_path)

    front_img = get_card_front_image(card)
    return {
        "card_id": card.id,
        "picture_path": front_img,
        "front_img": front_img,
        "back_img": getattr(card, "back_img", None),
        "gallery": list(getattr(card, "gallery", None) or []),
        "color_value": card.color_value,
        "image_slot": image_slot,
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

@cards_router.post("/cards/create")
async def create_card(
    request: Request,
    name: str = Form(...),
    card_type: Optional[str] = Form("pokemon"),
    display_name: Optional[str] = Form(None, max_length=100),
    language: Optional[str] = Form(None, max_length=30),
    energy_type: Optional[str] = Form(None, max_length=30),
    color: Optional[str] = Form(None, max_length=30),
    body_text: Optional[str] = Form(None),
    extra_name_text: Optional[str] = Form(None, max_length=100),
    flavor_text: Optional[str] = Form(None),
    stage: Optional[str] = Form(None, max_length=30),
    evolves_from: Optional[str] = Form(None),
    evolves_to: Optional[str] = Form(None),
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
    is_acespec: bool = Form(False),
    is_supporter: bool = Form(False),
    is_tool: bool = Form(False),
    is_stadium: bool = Form(False),
    is_fossil: bool = Form(False),
    is_special: bool = Form(False),
    energies_provided: Optional[str] = Form(None),
    release_year: Optional[str] = Form(None),
    stamp: Optional[str] = Form(None, max_length=50),
    holo_type: Optional[str] = Form(None, max_length=50),
    card_owner_id: Optional[str] = Form(None),
    energy_type_1: Optional[str] = Form(None),
    energy_type_2: Optional[str] = Form(None),
    extra_text_name: Optional[str] = Form(None, max_length=100),
    rarity: Optional[str] = Form(None, max_length=50),
    hp: Optional[str] = Form(None),
    level: Optional[str] = Form(None),
    group_id: Optional[str] = Form(None),
    group_ids: Optional[List[str]] = Form(None),
    holo_pattern: Optional[str] = Form(None),
    collection_name: Optional[str] = Form(None),
    number: Optional[str] = Form(None),
    number_in_set: Optional[str] = Form(None),
    collection_number: Optional[str] = Form(None),
    total_number: Optional[str] = Form(None),
    quantity: int = Form(1, ge=0),
    value: Optional[str] = Form(None),
    extra_data: Optional[str] = Form(None),
    picture: UploadFile = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    selected_card_type = parse_card_type(
        card_type if isinstance(card_type, str) else "pokemon"
    )
    parsed_form = parse_card_form_values(
        value=value,
        release_year=release_year,
        card_owner_id=card_owner_id,
        rarity=rarity,
        hp=hp,
        level=level,
        energies_provided=energies_provided,
        energy_type_1=energy_type_1,
        energy_type_2=energy_type_2,
        condition=condition,
        allow_rainbow=selected_card_type == "energy",
    )
    card_owner_id = parsed_form.card_owner_id
    hp = parsed_form.hp
    level = parsed_form.level
    parsed_total = parse_optional_form_int(
        total_number,
        "Set card total",
        minimum=0,
    )

    selected_groups = await get_owned_card_groups(
        db,
        current_user.id,
        group_ids,
        legacy_group_id=group_id,
    )
    group = selected_groups[0] if selected_groups else None
    card_set = await get_or_create_card_set(
        db,
        name=collection_name,
        code=set_code,
        language=language,
        release_year=parsed_form.release_year,
        total_number=parsed_total,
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
    if isinstance(extra_data, str) and extra_data:
        try:
            extra_data_dict = json.loads(extra_data)
        except:
            pass
    
    shared_card_fields = build_shared_card_fields(
        parsed_form,
        display_name=display_name,
        language=language,
        energy_type=energy_type,
        color=color,
        body_text=body_text,
        extra_name_text=extra_name_text,
        extra_text_name=extra_text_name,
        flavor_text=flavor_text,
        artist=artist,
        stamp=stamp,
        holo_type=holo_type,
        holo_pattern=holo_pattern,
        number_in_set=number_in_set,
        number=number,
        collection_number=collection_number,
        quantity=quantity,
        card_set=card_set,
        group_id=group.id if group else None,
    )
    card_values = {
        **shared_card_fields,
        "color_value": color_value if picture_path else None,
        "front_img": picture_path,
        "owner_id": current_user.id,
    }
    if selected_card_type == "pokemon":
        card_values.update({
            "is_ex": is_ex is True,
            "is_big_ex": is_big_ex is True,
            "is_mega": is_mega is True,
            "is_v": is_v is True,
            "is_vmax": is_vmax is True,
            "is_vstar": is_vstar is True,
            "is_delta_species": is_delta_species is True,
            "is_team_rocket": is_team_rocket is True,
            "is_shiny": is_shiny is True,
            "is_radiant": is_radiant is True,
            "is_dark": is_dark is True,
            "is_light": is_light is True,
            "card_owner_id": card_owner_id,
            "energy_types": parsed_form.energy_types,
            "hp": hp,
            "level": level,
            "stage": clean_optional_form_text(stage),
            "evolves_from": clean_optional_form_text(evolves_from),
            "evolves_to": clean_optional_form_text(evolves_to),
            "extra_data": extra_data_dict,
        })
    elif selected_card_type == "trainer":
        card_values.update({
            "is_acespec": is_acespec is True,
            "is_supporter": is_supporter is True,
            "is_tool": is_tool is True,
            "is_stadium": is_stadium is True,
            "is_fossil": is_fossil is True,
        })
    else:
        card_values.update({
            "is_special": is_special is True,
            "is_acespec": is_acespec is True,
            "energies_provided": parsed_form.energies_provided,
        })
    new_card = CARD_TYPE_CLASSES[selected_card_type](name=name, **card_values)
    new_card.groups = selected_groups
    if selected_card_type == "pokemon":
        new_card.pokemons_in_art = await pokemon_for_card_name(db, name)
    
    db.add(new_card)
    await db.commit()
    
    destination = f"/cards?group_id={group.id}" if group else "/cards"
    return RedirectResponse(url=destination, status_code=303)

@cards_router.get("/cards/edit/{card_id}", response_class=HTMLResponse)
async def edit_card_page(
    request: Request,
    card_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Card)
        .options(selectinload(Card.card_set))
        .options(selectinload(Card.groups))
        .options(selectinload(Card.pokemons_in_art))
        .where(Card.id == card_id, Card.owner_id == current_user.id)
    )
    card = result.scalar_one_or_none()
    
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    
    groups = await list_user_card_groups(db, current_user.id)
    card_sets = await list_card_sets(db)
    selected_group_ids = [group.id for group in card.groups]
    if card.group_id is not None and card.group_id not in selected_group_ids:
        selected_group_ids.append(card.group_id)
    return templates.TemplateResponse(
        "edit.html", 
        {
            "request": request,
            "card": card,
            "card_image_items": get_card_image_items(card),
            "groups": groups,
            "selected_group_ids": selected_group_ids,
            "origin_region": origin_region_for_card(
                card_type=card.card_type,
                name=card.name,
                extra_name_text=card.extra_name_text,
                pokemons=card.pokemons_in_art,
            ),
            "card_sets": card_sets,
            "user": current_user,
            "card_conditions": CARD_CONDITIONS,
            "card_languages": CARD_LANGUAGES,
            "card_language_codes": CARD_LANGUAGE_CODES,
            "card_language_flags": CARD_LANGUAGE_FLAGS,
            "card_language_flag_emojis": CARD_LANGUAGE_FLAG_EMOJIS,
            "card_types": CARD_TYPES,
            "card_rarities": CARD_RARITIES,
            "card_artists": CARD_ARTISTS,
            "pokemon_energy_types": POKEMON_ENERGY_TYPES,
            "pokemon_names": POKEMON_NAME_OPTIONS,
        }
    )

@cards_router.post("/cards/edit/{card_id}")
async def edit_card(
    request: Request,
    card_id: int,
    name: str = Form(...),
    card_type: Optional[str] = Form(None),
    display_name: Optional[str] = Form(None, max_length=100),
    language: Optional[str] = Form(None, max_length=30),
    energy_type: Optional[str] = Form(None, max_length=30),
    color: Optional[str] = Form(None, max_length=30),
    body_text: Optional[str] = Form(None),
    extra_name_text: Optional[str] = Form(None, max_length=100),
    flavor_text: Optional[str] = Form(None),
    stage: Optional[str] = Form(None, max_length=30),
    evolves_from: Optional[str] = Form(None),
    evolves_to: Optional[str] = Form(None),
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
    is_acespec: bool = Form(False),
    is_supporter: bool = Form(False),
    is_tool: bool = Form(False),
    is_stadium: bool = Form(False),
    is_fossil: bool = Form(False),
    is_special: bool = Form(False),
    energies_provided: Optional[str] = Form(None),
    release_year: Optional[str] = Form(None),
    stamp: Optional[str] = Form(None, max_length=50),
    holo_type: Optional[str] = Form(None, max_length=50),
    card_owner_id: Optional[str] = Form(None),
    energy_type_1: Optional[str] = Form(None),
    energy_type_2: Optional[str] = Form(None),
    extra_text_name: Optional[str] = Form(None, max_length=100),
    rarity: Optional[str] = Form(None, max_length=50),
    hp: Optional[str] = Form(None),
    level: Optional[str] = Form(None),
    group_id: Optional[str] = Form(None),
    group_ids: Optional[List[str]] = Form(None),
    holo_pattern: Optional[str] = Form(None),
    collection_name: Optional[str] = Form(None),
    number: Optional[str] = Form(None),
    number_in_set: Optional[str] = Form(None),
    collection_number: Optional[str] = Form(None),
    total_number: Optional[str] = Form(None),
    quantity: int = Form(1, ge=0),
    value: Optional[str] = Form(None),
    extra_data: Optional[str] = Form(None),
    picture: UploadFile = File(None),
    back_picture: UploadFile = File(None),
    gallery_pictures: Optional[List[UploadFile]] = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Card)
        .options(
            selectinload(Card.card_set),
            selectinload(Card.groups),
            selectinload(Card.pokemons_in_art),
        )
        .where(Card.id == card_id, Card.owner_id == current_user.id)
    )
    card = result.scalar_one_or_none()
    
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    current_card_type = getattr(card, "card_type", "pokemon") or "pokemon"
    target_card_type = parse_card_type(
        card_type if isinstance(card_type, str) else current_card_type
    )
    is_pokemon_card = target_card_type == "pokemon"
    is_trainer_card = target_card_type == "trainer"
    is_energy_card = target_card_type == "energy"
    parsed_form = parse_card_form_values(
        value=value,
        release_year=release_year,
        card_owner_id=card_owner_id,
        rarity=rarity,
        hp=hp,
        level=level,
        energies_provided=energies_provided,
        energy_type_1=energy_type_1,
        energy_type_2=energy_type_2,
        condition=condition,
        allow_rainbow=target_card_type == "energy",
    )
    card_owner_id = parsed_form.card_owner_id
    hp = parsed_form.hp
    level = parsed_form.level
    parsed_total = parse_optional_form_int(
        total_number,
        "Set card total",
        minimum=0,
    )

    selected_groups = await get_owned_card_groups(
        db,
        current_user.id,
        group_ids,
        legacy_group_id=group_id,
    )
    group = selected_groups[0] if selected_groups else None
    card_set = await get_or_create_card_set(
        db,
        name=collection_name,
        code=set_code,
        language=language,
        release_year=parsed_form.release_year,
        total_number=parsed_total,
    )

    # Update fields
    shared_card_fields = build_shared_card_fields(
        parsed_form,
        display_name=display_name,
        language=language,
        energy_type=energy_type,
        color=color,
        body_text=body_text,
        extra_name_text=extra_name_text,
        extra_text_name=extra_text_name,
        flavor_text=flavor_text,
        artist=artist,
        stamp=stamp,
        holo_type=holo_type,
        holo_pattern=holo_pattern,
        number_in_set=number_in_set,
        number=number,
        collection_number=collection_number,
        quantity=quantity,
        card_set=card_set,
        group_id=group.id if group else None,
    )
    card.name = name
    for field_name, field_value in shared_card_fields.items():
        setattr(card, field_name, field_value)
    card.groups = selected_groups
    linked_pokemons: list[Pokemon] = []
    if is_pokemon_card:
        for field_name, flag_value in (
            ("is_ex", is_ex),
            ("is_big_ex", is_big_ex),
            ("is_mega", is_mega),
            ("is_v", is_v),
            ("is_vmax", is_vmax),
            ("is_vstar", is_vstar),
            ("is_delta_species", is_delta_species),
            ("is_team_rocket", is_team_rocket),
            ("is_shiny", is_shiny),
            ("is_radiant", is_radiant),
            ("is_dark", is_dark),
            ("is_light", is_light),
        ):
            setattr(card, field_name, flag_value is True)
        card.card_owner_id = card_owner_id
        card.energy_types = parsed_form.energy_types
        card.hp = hp
        card.level = level
        card.stage = clean_optional_form_text(stage)
        card.evolves_from = clean_optional_form_text(evolves_from)
        card.evolves_to = clean_optional_form_text(evolves_to)
        linked_pokemons = await pokemon_for_card_name(db, name)
        if target_card_type == current_card_type:
            card.pokemons_in_art = linked_pokemons
    elif is_trainer_card:
        for field_name, flag_value in (
            ("is_acespec", is_acespec),
            ("is_supporter", is_supporter),
            ("is_tool", is_tool),
            ("is_stadium", is_stadium),
            ("is_fossil", is_fossil),
        ):
            setattr(card, field_name, flag_value is True)
    elif is_energy_card:
        card.is_special = is_special is True
        card.is_acespec = is_acespec is True
        card.energies_provided = parsed_form.energies_provided

    if is_pokemon_card and isinstance(extra_data, str) and extra_data:
        try:
            card.extra_data = json.loads(extra_data)
        except:
            pass
    
    gallery_uploads = [
        upload
        for upload in (
            gallery_pictures if isinstance(gallery_pictures, list) else []
        )
        if upload and getattr(upload, "filename", None)
    ]
    if len(gallery_uploads) > 3:
        raise HTTPException(
            status_code=422,
            detail="Choose up to 3 gallery images.",
        )
    validated_gallery_uploads = []
    for upload in gallery_uploads:
        content = await upload.read()
        try:
            extension = card_image_extension(upload.content_type, content)
        except ValueError as error:
            raise HTTPException(status_code=415, detail=str(error)) from error
        try:
            await run_in_threadpool(calculate_color_value, content)
        except ValueError as error:
            raise HTTPException(
                status_code=415,
                detail="A gallery image could not be decoded safely.",
            ) from error
        validated_gallery_uploads.append((content, extension))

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
        old_front_image = get_card_front_image(card)
        if old_front_image and os.path.exists(f"static/{old_front_image}"):
            os.remove(f"static/{old_front_image}")
        
        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{picture.filename}"
        file_path = f"static/uploads/{filename}"
        with open(file_path, "wb") as f:
            f.write(content)
        set_card_front_image(card, f"uploads/{filename}")
        card.color_value = uploaded_color_value

    if back_picture and getattr(back_picture, "filename", None):
        content = await back_picture.read()
        try:
            await run_in_threadpool(calculate_color_value, content)
        except ValueError as error:
            raise HTTPException(
                status_code=415,
                detail="The uploaded back image could not be decoded safely.",
            ) from error
        try:
            extension = card_image_extension(back_picture.content_type, content)
        except ValueError:
            extension = Path(back_picture.filename or "").suffix.lower()
            if extension == ".jpeg":
                extension = ".jpg"
            if extension not in {
                ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff",
            }:
                extension = ".jpg"

        old_back_image = getattr(card, "back_img", None)
        if old_back_image and os.path.exists(f"static/{old_back_image}"):
            os.remove(f"static/{old_back_image}")

        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex}{extension}"
        file_path = f"static/uploads/{filename}"
        os.makedirs("static/uploads", exist_ok=True)
        with open(file_path, "wb") as f:
            f.write(content)
        card.back_img = f"uploads/{filename}"

    old_gallery_images = list(getattr(card, "gallery", None) or [])
    new_gallery_paths = []
    if validated_gallery_uploads:
        os.makedirs("static/uploads", exist_ok=True)
        try:
            for content, extension in validated_gallery_uploads:
                filename = f"{uuid.uuid4().hex}{extension}"
                file_path = os.path.join("static", "uploads", filename)
                with open(file_path, "wb") as image_file:
                    image_file.write(content)
                new_gallery_paths.append(f"uploads/{filename}")
        except Exception:
            for image_path in new_gallery_paths:
                absolute_path = _resolve_grid_asset_path(image_path)
                if absolute_path is not None:
                    try:
                        absolute_path.unlink()
                    except OSError:
                        logger.exception(
                            "Could not remove incomplete gallery image %s",
                            absolute_path,
                        )
            raise
        card.gallery = new_gallery_paths

    card.updated_at = datetime.utcnow()
    if target_card_type != current_card_type:
        replacement_values = {
            "display_name": card.display_name,
            "language": card.language,
            "energy_type": card.energy_type,
            "holo_pattern": card.holo_pattern,
            "number": card.number,
            "collection_number": card.collection_number,
            "condition": card.condition,
            "artist": card.artist,
            "stamp": card.stamp,
            "holo_type": card.holo_type,
            "color": card.color,
            "body_text": card.body_text,
            "extra_name_text": card.extra_name_text,
            "flavor_text": card.flavor_text,
            "rarity": card.rarity,
            "release_year": card.release_year,
            "color_value": card.color_value,
            "front_img": get_card_front_image(card),
            "back_img": getattr(card, "back_img", None),
            "gallery": list(getattr(card, "gallery", None) or []),
            "quantity": card.quantity,
            "value": card.value,
            "created_at": card.created_at,
            "updated_at": card.updated_at,
            "owner_id": card.owner_id,
            "card_set": card.card_set,
            "group_id": card.group_id,
        }
        if is_pokemon_card:
            replacement_values.update({
                "is_ex": is_ex is True,
                "is_big_ex": is_big_ex is True,
                "is_mega": is_mega is True,
                "is_v": is_v is True,
                "is_vmax": is_vmax is True,
                "is_vstar": is_vstar is True,
                "is_delta_species": is_delta_species is True,
                "is_team_rocket": is_team_rocket is True,
                "is_shiny": is_shiny is True,
                "is_radiant": is_radiant is True,
                "is_dark": is_dark is True,
                "is_light": is_light is True,
                "card_owner_id": card_owner_id,
                "energy_types": parsed_form.energy_types,
                "hp": hp,
                "level": level,
                "stage": clean_optional_form_text(stage),
                "evolves_from": clean_optional_form_text(evolves_from),
                "evolves_to": clean_optional_form_text(evolves_to),
                "extra_data": getattr(card, "extra_data", None),
            })
        elif is_trainer_card:
            replacement_values.update({
                "is_acespec": is_acespec is True,
                "is_supporter": is_supporter is True,
                "is_tool": is_tool is True,
                "is_stadium": is_stadium is True,
                "is_fossil": is_fossil is True,
            })
        else:
            replacement_values.update({
                "is_special": is_special is True,
                "is_acespec": is_acespec is True,
                "energies_provided": parsed_form.energies_provided,
            })

        replacement = CARD_TYPE_CLASSES[target_card_type](
            name=card.name,
            **replacement_values,
        )
        replacement.groups = selected_groups
        if is_pokemon_card:
            replacement.pokemons_in_art = linked_pokemons
        db.add(replacement)
        await db.flush()
        await db.delete(card)
        card = replacement

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        for image_path in new_gallery_paths:
            absolute_path = _resolve_grid_asset_path(image_path)
            if absolute_path is not None:
                try:
                    absolute_path.unlink()
                except OSError:
                    logger.exception(
                        "Could not remove failed gallery image upload %s",
                        absolute_path,
                    )
        raise

    if gallery_uploads:
        retained_images = set(get_card_image_paths(card))
        for image_path in old_gallery_images:
            if image_path in retained_images:
                continue
            old_path = _resolve_grid_asset_path(image_path)
            if old_path is not None:
                try:
                    old_path.unlink()
                except OSError:
                    logger.exception(
                        "Could not remove replaced gallery image %s",
                        old_path,
                    )

    accept_header = getattr(request, "headers", {}).get("accept", "").lower()
    if "application/json" in accept_header:
        return {
            "id": card.id,
            "name": card.name,
            "card_type": getattr(card, "card_type", "pokemon"),
            "display_name": card.display_name,
            "language": card.language,
            "energy_type": card.energy_type,
            "energy_types": card.energy_types,
            "holo_type": card.holo_type,
            "color": card.color,
            "body_text": card.body_text,
            "extra_name_text": card.extra_name_text,
            "flavor_text": card.flavor_text,
            "holo_pattern": card.holo_pattern,
            "collection_name": card.card_set.name if card.card_set else None,
            "set_image_urls": (
                set_image_urls(card.card_set.name) if card.card_set else None
            ),
            "set_code": (
                card.card_set.ptcgo_code or card.card_set.code
                if card.card_set
                else None
            ),
            "set_display_total": (
                card.card_set.display_card_total
                if card.card_set
                else None
            ),
            "release_year": card.release_year if card.release_year is not None else (
                card.card_set.release_year if card.card_set else None
            ),
            "number": card.number,
            "collection_number": card.collection_number,
            "quantity": card.quantity,
            "value": card.value,
            "condition": card.condition,
            "origin_region_name": origin_region_name_for_card(
                card_type=getattr(card, "card_type", "pokemon"),
                name=card.name,
                extra_name_text=getattr(card, "extra_name_text", None),
                pokemons=getattr(card, "pokemons_in_art", []),
            ),
            "pokedex_id": _pokedex_id_for_card(card),
            "color_value": card.color_value,
            "picture_path": get_card_front_image(card),
            "front_img": get_card_front_image(card),
            "back_img": getattr(card, "back_img", None),
            "gallery": list(getattr(card, "gallery", None) or []),
            "image_items": get_card_image_items(card),
            "has_image": bool(
                get_card_front_image(card)
                and os.path.exists(f"static/{get_card_front_image(card)}")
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
    
    return RedirectResponse(url=f"/cards/{card.id}", status_code=303)

@cards_router.get("/cards/{card_id}", response_class=HTMLResponse)
async def card_detail_page(
    request: Request,
    card_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Card).options(
            selectinload(Card.group),
            selectinload(Card.groups),
            selectinload(Card.card_set),
            selectinload(Card.pokemons_in_art),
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
            "card_image_items": get_card_image_items(card),
            "pokemon_energy_types": POKEMON_ENERGY_TYPES,
            "group_color_text": CARD_GROUP_TEXT_COLORS,
            "origin_region": origin_region_for_card(
                card_type=card.card_type,
                name=card.name,
                extra_name_text=card.extra_name_text,
                pokemons=card.pokemons_in_art,
            ),
            "has_image": bool(
                get_card_front_image(card)
                and os.path.exists(f"static/{get_card_front_image(card)}")
            ),
        },
    )


@cards_router.get("/cards/{card_id}/gallery", response_class=HTMLResponse)
async def card_gallery_page(
    request: Request,
    card_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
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

    front_img = getattr(card, "front_img", None) or getattr(card, "picture_path", None)
    back_img = getattr(card, "back_img", None)
    gallery_images = list(getattr(card, "gallery", None) or [])
    if "application/json" in request.headers.get("accept", "").lower():
        return {
            "card_id": card.id,
            "front_img": front_img,
            "back_img": back_img,
            "gallery": gallery_images,
        }

    images = []
    if front_img:
        images.append({"label": "Front", "path": front_img, "kind": "front"})
    if back_img:
        images.append({"label": "Back", "path": back_img, "kind": "back"})
    for index, image_path in enumerate(gallery_images, start=1):
        if image_path:
            images.append({
                "label": f"Gallery {index}",
                "path": image_path,
                "kind": "gallery",
            })

    return templates.TemplateResponse(
        "card_gallery.html",
        {
            "request": request,
            "user": current_user,
            "card": card,
            "images": images,
        },
    )


@cards_router.patch("/api/cards/{card_id}/quantity")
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


@cards_router.patch("/api/cards/{card_id}/name")
async def update_card_name(
    card_id: int,
    update: CardNameUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if update.name is None and update.display_name is None:
        raise HTTPException(
            status_code=422,
            detail="Enter a card name or display name.",
        )
    result = None
    if update.name is not None:
        result = await persist_card_name(
            db,
            card_id,
            current_user.id,
            update.name,
        )
    if update.display_name is not None:
        result = await persist_card_display_name(
            db,
            card_id,
            current_user.id,
            update.display_name,
        )
    return result


@cards_router.patch("/api/cards/bulk")
async def bulk_update_cards(
    update: BulkCardUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    condition = (update.condition or "").strip() or None
    if condition is not None and condition not in CARD_CONDITIONS:
        raise HTTPException(
            status_code=422,
            detail="Choose one of the available card conditions.",
        )
    return await persist_bulk_card_update(
        db,
        update.card_ids,
        current_user.id,
        condition=condition,
        value=update.value,
        group_id=update.group_id,
    )


@cards_router.patch("/api/cards/{card_id}/value")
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

@cards_router.post("/cards/delete/{card_id}")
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
    
    # Delete images if they exist
    for image_path in get_card_image_paths(card):
        absolute_path = f"static/{image_path}"
        if os.path.exists(absolute_path):
            os.remove(absolute_path)
    
    await db.delete(card)
    await db.commit()

    if "application/json" in request.headers.get("accept", "").lower():
        return {"deleted_id": card_id}

    return RedirectResponse(url="/cards", status_code=303)

@cards_router.post("/cards/delete-selected")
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
        for image_path in get_card_image_paths(card):
            absolute_path = f"static/{image_path}"
            if os.path.exists(absolute_path):
                os.remove(absolute_path)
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
    new_user = AdminUser(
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


app.include_router(cards_router)
