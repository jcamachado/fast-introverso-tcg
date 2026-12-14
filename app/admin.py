# app/admin.py
from fastapi import FastAPI, Request
from fastadmin import ModelAdmin, register, fastapi_app
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import (
    EnergyCard,
    Pokemon,
    PokemonCard,
    TrainerCard,
    User,
    CardSet,
)
from app.auth import get_current_user
from datetime import datetime

# ===== USER ADMIN =====
@register
class UserAdmin(ModelAdmin):
    model = User
    icon = "fa-users"
    list_display = ["id", "username", "email", "is_admin", "is_active", "created_at"]
    list_display_links = ["id", "username"]
    search_fields = ["username", "email"]
    list_filter = ["is_admin", "is_active", "created_at"]
    list_per_page = 25
    ordering = ["-created_at"]
    
    # Fields to show in detail view
    fields = ["username", "email", "is_admin", "is_active", "created_at", "updated_at"]
    readonly_fields = ["id", "created_at", "updated_at"]
    
    # Exclude fields from forms
    exclude = ["password_hash"]
    
    # Custom actions
    actions = ["make_admin", "remove_admin", "activate_users", "deactivate_users"]
    
    async def get_queryset(self, request: Request, session: AsyncSession):
        """Show all users to admins"""
        query = select(self.model)
        result = await session.execute(query)
        return result.scalars().all()
    
    async def make_admin(self, request: Request, session: AsyncSession, ids: list):
        """Make selected users admin"""
        result = await session.execute(
            select(self.model).where(self.model.id.in_(ids))
        )
        users = result.scalars().all()
        for user in users:
            user.is_admin = True
        await session.commit()
        return f"{len(users)} users were made admin"
    
    async def remove_admin(self, request: Request, session: AsyncSession, ids: list):
        """Remove admin status from selected users"""
        result = await session.execute(
            select(self.model).where(self.model.id.in_(ids))
        )
        users = result.scalars().all()
        for user in users:
            # Don't remove admin from the last admin
            if user.is_admin:
                user.is_admin = False
        await session.commit()
        return f"{len(users)} users had admin status removed"
    
    async def activate_users(self, request: Request, session: AsyncSession, ids: list):
        """Activate selected users"""
        result = await session.execute(
            select(self.model).where(self.model.id.in_(ids))
        )
        users = result.scalars().all()
        for user in users:
            user.is_active = True
        await session.commit()
        return f"{len(users)} users activated"
    
    async def deactivate_users(self, request: Request, session: AsyncSession, ids: list):
        """Deactivate selected users"""
        result = await session.execute(
            select(self.model).where(self.model.id.in_(ids))
        )
        users = result.scalars().all()
        for user in users:
            user.is_active = False
        await session.commit()
        return f"{len(users)} users deactivated"

# ===== CARD ADMIN =====
@register
class CardAdmin(ModelAdmin):
    model = PokemonCard
    icon = "fa-id-card"
    list_display = ["id", "name", "display_name", "language", "holo_pattern", "card_set", "quantity", "value", "owner", "created_at"]
    list_display_links = ["id", "name"]
    search_fields = ["name", "display_name", "language", "holo_pattern", "number", "collection_number"]
    list_filter = ["created_at", "owner_id"]
    list_per_page = 25
    ordering = ["-created_at", "name"]
    
    fields = [
        "name", "holo_pattern", "card_set", "number", "collection_number",
        "display_name", "language",
        "energy_type", "color", "body_text", "extra_name_text", "flavor_text",
        "release_year", "condition", "artist", "is_ex", "is_big_ex",
        "is_mega", "is_v", "is_vmax", "is_vstar", "is_delta_species",
        "is_team_rocket", "is_shiny", "is_radiant", "is_dark",
        "is_light", "stamp", "holo_type", "card_owner_id",
        "energy_types", "color_value", "rarity", "hp",
        "level", "stage", "evolves_from", "evolves_to",
        "quantity", "value", "owner",
        "picture_path", "extra_data",
        "created_at", "updated_at"
    ]
    readonly_fields = ["id", "created_at", "updated_at"]
    
    # Custom display
    async def owner(self, request: Request, obj: PokemonCard):
        """Display owner name instead of ID"""
        return f"User #{obj.owner_id}" if obj.owner_id else "Unknown"
    
    async def get_queryset(self, request: Request, session: AsyncSession):
        """Show all cards to admins"""
        query = select(self.model)
        result = await session.execute(query)
        return result.scalars().all()
    
    async def get_context(self, request: Request, context: dict, session: AsyncSession):
        """Add extra context to the view"""
        context.update({
            "total_cards": await session.scalar(select(self.model).count()),
            "total_users": await session.scalar(select(User).count()),
        })
        return context


@register
class PokemonAdmin(ModelAdmin):
    model = Pokemon
    icon = "fa-paw"
    list_display = ["pokedex_id", "name", "is_baby", "origin_region"]
    list_display_links = ["pokedex_id", "name"]
    search_fields = ["name", "name_en", "name_ptbr"]
    list_filter = ["is_baby", "origin_region"]
    ordering = ["pokedex_id"]
    fields = [
        "pokedex_id",
        "name",
        "name_ptbr",
        "name_en",
        "name_es",
        "name_jp",
        "name_fr",
        "name_kr",
        "name_cn",
        "name_de",
        "name_it",
        "is_baby",
        "evolution_line_dex_id",
        "evolution_line_position",
        "origin_region",
        "types",
    ]
    readonly_fields = ["pokedex_id"]


@register
class TrainerCardAdmin(ModelAdmin):
    model = TrainerCard
    icon = "fa-id-card"
    list_display = ["id", "name", "display_name", "language", "card_set", "quantity", "value"]
    list_display_links = ["id", "name"]
    search_fields = ["name", "display_name", "language", "number"]
    list_filter = ["created_at", "owner_id"]
    fields = [
        "name", "display_name", "language", "card_set", "number", "condition",
        "artist", "holo_type", "stamp",
        "color", "body_text", "extra_name_text", "flavor_text", "rarity",
        "is_acespec", "is_supporter", "is_tool", "is_stadium", "is_fossil",
        "quantity", "value", "owner",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]


@register
class EnergyCardAdmin(ModelAdmin):
    model = EnergyCard
    icon = "fa-id-card"
    list_display = ["id", "name", "display_name", "energy_type", "is_special", "quantity", "value"]
    list_display_links = ["id", "name"]
    search_fields = ["name", "display_name", "energy_type", "number"]
    list_filter = ["created_at", "owner_id"]
    fields = [
        "name", "display_name", "language", "energy_type", "is_special",
        "energies_provided", "card_set", "number",
        "condition", "artist", "holo_type", "stamp", "color", "body_text",
        "extra_name_text", "flavor_text", "rarity", "quantity", "value", "owner",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]


@register
class CardSetAdmin(ModelAdmin):
    model = CardSet
    icon = "fa-layer-group"
    list_display = [
        "id",
        "name",
        "code",
        "language",
        "series",
        "ptcgo_code",
        "display_card_total",
        "real_card_total",
        "release_year",
    ]
    list_display_links = ["id", "name"]
    search_fields = ["name", "code", "ptcgo_code", "series", "language"]
    list_filter = ["language", "series", "release_year"]
    fields = [
        "name",
        "code",
        "language",
        "series",
        "display_card_total",
        "real_card_total",
        "release_year",
        "legalities",
        "ptcgo_code",
        "release_date",
        "source_updated_at",
        "images",
        "list_of_images",
    ]
    readonly_fields = ["id"]

# ===== SETUP FUNCTION =====
def setup_admin(app):
    """Setup FastAdmin with custom configuration"""
    # Create admin app
    admin_app = fastapi_app(app)
    
    # Mount admin at /admin
    app.mount("/admin", admin_app)
    
    print("✓ Admin panel mounted at /admin")
    print("  • Users: /admin/user")
    print("  • Cards: /admin/card")
    
    return admin_app
