# app/admin.py
"""SQLAdmin dashboard, mounted at a configurable (ideally secret) path.

Set ADMIN_PATH to a long, hard-to-guess path (e.g. /admin-<random>) to mask
the real panel. When the real path is not /admin, a decoy honeypot login is
served at /admin instead. Access always requires an existing account with
admin rights (AdminUser accounts or the legacy is_admin flag; credentials are
checked against the same users table).
"""
import asyncio
import logging
import os
from typing import Optional

from fastapi import Request
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.middleware import Middleware
from starlette.middleware.sessions import SessionMiddleware

from app.auth import (
    SESSION_COOKIE_NAME,
    get_session_secret_key,
    get_session_user_id,
    verify_password,
)
from app.database import DATABASE_URL
from app.models import (
    AdminUser,
    CardGroup,
    CardSet,
    EnergyCard,
    Pokemon,
    PokemonCard,
    TrainerCard,
    User,
)

logger = logging.getLogger(__name__)


def _sync_database_url(url: str) -> str:
    if "+aiosqlite" in url:
        return url.replace("+aiosqlite", "")
    if "+asyncpg" in url:
        return url.replace("+asyncpg", "+psycopg2")
    return url


sync_engine = create_engine(_sync_database_url(DATABASE_URL))
SyncSession = sessionmaker(sync_engine, expire_on_commit=False)


def _load_admin_user(user_id: object) -> Optional[User]:
    try:
        numeric_id = int(user_id)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    with SyncSession() as session:
        user = session.execute(
            select(User).where(User.id == numeric_id)
        ).scalar_one_or_none()
    if user is None or not user.can_admin:
        return None
    return user


class CardAdminAuthentication(AuthenticationBackend):
    def __init__(self, secret_key: str) -> None:
        super().__init__(secret_key)
        # Use a dedicated cookie so the admin session never overwrites the
        # main app's signed "session" cookie (and vice versa).
        self.middlewares = [
            Middleware(
                SessionMiddleware,
                secret_key=secret_key,
                session_cookie="admin_session",
            )
        ]

    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = str(form.get("username") or "").strip()
        password = str(form.get("password") or "")
        if not username or not password:
            return False

        with SyncSession() as session:
            user = session.execute(
                select(User).where(User.username == username)
            ).scalar_one_or_none()
        if (
            user is None
            or not user.can_admin
            or not verify_password(password, user.password_hash)
        ):
            return False

        request.session["admin_user_id"] = user.id
        return True

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> Response | bool:
        # Return False (rather than redirecting to the app's /login) so
        # SQLAdmin sends visitors to its own login page under the secret
        # admin path, keeping the two environments separate. Admins already
        # signed in to the main app go straight to the panel.
        user_id = request.session.get("admin_user_id")
        if user_id is not None and _load_admin_user(user_id) is not None:
            return True

        main_user_id = get_session_user_id(
            request.cookies.get(SESSION_COOKIE_NAME)
        )
        if main_user_id is not None:
            main_user = _load_admin_user(main_user_id)
            if main_user is not None:
                request.session["admin_user_id"] = main_user.id
                return True
        return False


class UserAdmin(ModelView, model=User):
    name = "User"
    name_plural = "Users"
    icon = "fa-solid fa-users"
    column_list = [User.id, User.username, User.email, User.display_name, User.store_name, User.is_admin, User.is_active, User.created_at]
    column_searchable_list = [User.username, User.email]
    column_sortable_list = [User.id, User.username, User.created_at]
    form_excluded_columns = [User.password_hash, User.created_at, User.updated_at, User.user_type]
    column_default_sort = [(User.created_at, True)]


class AdminUserAdmin(ModelView, model=AdminUser):
    name = "Admin User"
    name_plural = "Admin Users"
    icon = "fa-solid fa-user-shield"
    column_list = [AdminUser.id, AdminUser.username, AdminUser.email, AdminUser.display_name, AdminUser.store_name, AdminUser.is_superuser, AdminUser.is_active, AdminUser.created_at]
    column_searchable_list = [AdminUser.username, AdminUser.email]
    column_sortable_list = [AdminUser.id, AdminUser.username, AdminUser.created_at]
    form_excluded_columns = [AdminUser.password_hash, AdminUser.created_at, AdminUser.updated_at, AdminUser.user_type]
    column_default_sort = [(AdminUser.created_at, True)]


class CardGroupAdmin(ModelView, model=CardGroup):
    name = "Card Group"
    name_plural = "Card Groups"
    icon = "fa-solid fa-folder-open"
    column_list = [CardGroup.id, CardGroup.name, CardGroup.color, CardGroup.owner_id, CardGroup.created_at]
    column_searchable_list = [CardGroup.name]
    form_excluded_columns = [CardGroup.created_at]


class CardSetAdmin(ModelView, model=CardSet):
    name = "Card Set"
    name_plural = "Card Sets"
    icon = "fa-solid fa-layer-group"
    column_list = [
        CardSet.id, CardSet.name, CardSet.code, CardSet.ptcgo_code,
        CardSet.language, CardSet.series, CardSet.display_card_total,
        CardSet.release_year,
    ]
    column_searchable_list = [CardSet.name, CardSet.code, CardSet.ptcgo_code, CardSet.series]
    column_sortable_list = [CardSet.name, CardSet.release_year]
    column_default_sort = [(CardSet.release_year, False), (CardSet.name, False)]


class PokemonAdmin(ModelView, model=Pokemon):
    name = "Pokémon"
    name_plural = "Pokémon"
    icon = "fa-solid fa-paw"
    pk_endpoint = "pokedex_id"
    column_list = [Pokemon.pokedex_id, Pokemon.name, Pokemon.name_ptbr, Pokemon.name_en, Pokemon.is_baby, Pokemon.origin_region]
    column_searchable_list = [Pokemon.name, Pokemon.name_en, Pokemon.name_ptbr]
    column_sortable_list = [Pokemon.pokedex_id, Pokemon.name]
    column_default_sort = [(Pokemon.pokedex_id, False)]


_CARD_FORM_EXCLUDED = [
    PokemonCard.color_value,
    PokemonCard.picture_path,
    PokemonCard.pokemons_in_art,
    PokemonCard.created_at,
    PokemonCard.updated_at,
]


class PokemonCardAdmin(ModelView, model=PokemonCard):
    name = "Pokémon Card"
    name_plural = "Pokémon Cards"
    icon = "fa-solid fa-id-card"
    column_list = [PokemonCard.id, PokemonCard.name, PokemonCard.display_name, PokemonCard.language, PokemonCard.holo_pattern, PokemonCard.quantity, PokemonCard.value]
    column_searchable_list = [PokemonCard.name, PokemonCard.display_name, PokemonCard.number]
    column_sortable_list = [PokemonCard.name, PokemonCard.created_at, PokemonCard.value]
    column_default_sort = [(PokemonCard.created_at, True)]
    column_filters = [PokemonCard.owner_id, PokemonCard.card_set_id, PokemonCard.language]
    form_excluded_columns = _CARD_FORM_EXCLUDED + [PokemonCard.extra_data]


class TrainerCardAdmin(ModelView, model=TrainerCard):
    name = "Trainer Card"
    name_plural = "Trainer Cards"
    icon = "fa-solid fa-id-card"
    column_list = [TrainerCard.id, TrainerCard.name, TrainerCard.display_name, TrainerCard.language, TrainerCard.quantity, TrainerCard.value]
    column_searchable_list = [TrainerCard.name, TrainerCard.display_name, TrainerCard.number]
    column_sortable_list = [TrainerCard.name, TrainerCard.created_at, TrainerCard.value]
    column_default_sort = [(TrainerCard.created_at, True)]
    column_filters = [TrainerCard.owner_id, TrainerCard.card_set_id, TrainerCard.language]
    form_excluded_columns = _CARD_FORM_EXCLUDED


class EnergyCardAdmin(ModelView, model=EnergyCard):
    name = "Energy Card"
    name_plural = "Energy Cards"
    icon = "fa-solid fa-bolt"
    column_list = [EnergyCard.id, EnergyCard.name, EnergyCard.display_name, EnergyCard.is_special, EnergyCard.is_acespec, EnergyCard.quantity, EnergyCard.value]
    column_searchable_list = [EnergyCard.name, EnergyCard.display_name, EnergyCard.number]
    column_sortable_list = [EnergyCard.name, EnergyCard.created_at, EnergyCard.value]
    column_default_sort = [(EnergyCard.created_at, True)]
    column_filters = [EnergyCard.owner_id, EnergyCard.card_set_id, EnergyCard.language]
    form_excluded_columns = _CARD_FORM_EXCLUDED


def _honeypot_page(error: str = "") -> str:
    error_markup = f'<p style="color:#b91c1c">{error}</p>' if error else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Admin</title>
<meta name="robots" content="noindex, nofollow"></head>
<body style="font-family:system-ui,sans-serif;display:flex;justify-content:center;padding-top:15vh;background:#f4f6fb">
  <form method="post" action="/admin" style="background:#fff;padding:2rem;border-radius:12px;box-shadow:0 10px 30px rgba(0,0,0,.08);width:min(20rem,90vw)">
    <h1 style="font-size:1.25rem;margin-top:0">Admin</h1>
    {error_markup}
    <label>Username<input name="username" required style="display:block;width:100%;margin:.4rem 0 1rem;padding:.5rem;border:1px solid #ccc;border-radius:8px"></label>
    <label>Password<input name="password" type="password" required style="display:block;width:100%;margin:.4rem 0 1rem;padding:.5rem;border:1px solid #ccc;border-radius:8px"></label>
    <button type="submit" style="width:100%;padding:.55rem;border:0;border-radius:8px;background:#3157d5;color:#fff;cursor:pointer">Log in</button>
  </form>
</body>
</html>"""


def _register_honeypot(app) -> None:
    async def honeypot(request: Request) -> Response:
        if request.method == "POST":
            client = request.client.host if request.client else "unknown"
            logger.warning("Honeypot /admin login attempt from %s", client)
            await asyncio.sleep(2)
            return HTMLResponse(_honeypot_page("Invalid credentials."), status_code=400)
        return HTMLResponse(_honeypot_page())

    app.add_route("/admin", honeypot, methods=["GET", "POST"], include_in_schema=False)
    app.add_route("/admin/{full_path:path}", honeypot, methods=["GET", "POST"], include_in_schema=False)


def get_admin_path() -> str:
    return os.getenv("ADMIN_PATH", "/admin").strip().strip("/") or "admin"


def get_admin_base_url() -> str:
    return f"/{get_admin_path()}"


def setup_admin(app):
    raw_path = get_admin_path()
    base_url = f"/{raw_path}"

    admin = Admin(
        app,
        sync_engine,
        base_url=base_url,
        title="TCG Collection Manager Admin",
        authentication_backend=CardAdminAuthentication(get_session_secret_key()),
    )
    admin.add_view(UserAdmin)
    admin.add_view(AdminUserAdmin)
    admin.add_view(PokemonCardAdmin)
    admin.add_view(TrainerCardAdmin)
    admin.add_view(EnergyCardAdmin)
    admin.add_view(CardSetAdmin)
    admin.add_view(CardGroupAdmin)
    admin.add_view(PokemonAdmin)

    if raw_path != "admin":
        _register_honeypot(app)
        logger.info("Admin panel mounted at %s (honeypot decoy at /admin)", base_url)
    else:
        logger.warning(
            "Admin panel mounted at /admin. Set ADMIN_PATH to a long random "
            "path to mask the real admin URL behind the /admin honeypot."
        )
    return admin
