# app/models.py
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import relationship, synonym, validates
from sqlalchemy.sql import func
from app.database import Base
from app.card_metadata import validate_energy_types


user_follow_association = Table(
    "user_follows",
    Base.metadata,
    Column(
        "follower_id",
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "followed_id",
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    CheckConstraint(
        "follower_id <> followed_id",
        name="ck_user_follows_not_self",
    ),
    Index("ix_user_follows_followed_id", "followed_id"),
)


class User(Base):
    __tablename__ = "users"
    
    id = Column(
        String(36),
        primary_key=True,
        index=True,
        default=lambda: str(uuid.uuid4()),
    )
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(80), nullable=True)
    store_name = Column(String(80), nullable=True)
    grid_language = Column(
        String(10),
        nullable=False,
        default="pt-BR",
        server_default="pt-BR",
    )
    profile_image_path = Column(String(255), nullable=True)
    instagram_handle = Column(String(30), nullable=True)
    x_handle = Column(String(15), nullable=True)
    is_admin = Column(Boolean, default=False)
    user_type = Column(
        String(16),
        nullable=False,
        default="user",
        server_default="user",
        index=True,
    )
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    cards = relationship("Card", back_populates="owner", cascade="all, delete-orphan")
    card_groups = relationship(
        "CardGroup",
        back_populates="owner",
        cascade="all, delete-orphan"
    )
    following = relationship(
        "User",
        secondary=user_follow_association,
        primaryjoin=id == user_follow_association.c.follower_id,
        secondaryjoin=id == user_follow_association.c.followed_id,
        back_populates="followers",
    )
    followers = relationship(
        "User",
        secondary=user_follow_association,
        primaryjoin=id == user_follow_association.c.followed_id,
        secondaryjoin=id == user_follow_association.c.follower_id,
        back_populates="following",
    )

    def __str__(self):
        return self.username

    @property
    def can_admin(self) -> bool:
        return bool(
            getattr(self, "is_superuser", False)
            or self.is_admin
            or self.user_type == "admin"
        )

    __mapper_args__ = {
        "polymorphic_on": user_type,
        "polymorphic_identity": "user",
        "with_polymorphic": "*",
    }


class AdminUser(User):
    """Administrator account with superpowers over the whole collection."""

    is_superuser = Column(Boolean, nullable=False, default=True, server_default=true())

    __mapper_args__ = {"polymorphic_identity": "admin"}


class CardGroup(Base):
    __tablename__ = "card_groups"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_card_groups_owner_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    description = Column(String(300), nullable=True)
    color = Column(String(7), nullable=False, default="#475569", server_default="#475569")
    owner_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", back_populates="card_groups")
    cards = relationship("Card", back_populates="group", passive_deletes=True)
    member_cards = relationship(
        "Card",
        secondary="card_group_memberships",
        back_populates="groups",
        passive_deletes=True,
    )

    def __str__(self):
        return self.name


class CardSet(Base):
    __tablename__ = "card_sets"
    __table_args__ = (
        UniqueConstraint("code", "language", name="uq_card_sets_code_language"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    code = Column(String(30), nullable=True)
    language = Column(String(30), nullable=True)
    display_card_total = Column(Integer, nullable=True)
    real_card_total = Column(Integer, nullable=True)
    release_year = Column(Integer, nullable=True)
    series = Column(String(100), nullable=True)
    legalities = Column(JSON, nullable=True)
    ptcgo_code = Column(String(30), nullable=True)
    release_date = Column(String(20), nullable=True)
    source_updated_at = Column(String(30), nullable=True)
    images = Column(JSON, nullable=True)
    list_of_images = Column(JSON, nullable=True, default=list)

    total_number = synonym("display_card_total")
    real_total_number = synonym("real_card_total")

    cards = relationship("Card", back_populates="card_set")

    def __str__(self):
        return self.name


card_pokemon_association = Table(
    "card_pokemons",
    Base.metadata,
    Column(
        "card_id",
        Integer,
        ForeignKey("cards.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "pokemon_id",
        Integer,
        ForeignKey("pokemons.pokedex_id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

card_group_association = Table(
    "card_group_memberships",
    Base.metadata,
    Column(
        "card_id",
        Integer,
        ForeignKey("cards.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "group_id",
        Integer,
        ForeignKey("card_groups.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Index("ix_card_group_memberships_group_id", "group_id"),
)


class Pokemon(Base):
    __tablename__ = "pokemons"

    pokedex_id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    name_ptbr = Column(String(100), nullable=True)
    name_en = Column(String(100), nullable=True)
    name_es = Column(String(100), nullable=True)
    name_jp = Column(String(100), nullable=True)
    name_fr = Column(String(100), nullable=True)
    name_kr = Column(String(100), nullable=True)
    name_cn = Column(String(100), nullable=True)
    name_de = Column(String(100), nullable=True)
    name_it = Column(String(100), nullable=True)
    is_baby = Column(Boolean, nullable=True)
    evolution_line_dex_id = Column(
        Integer,
        ForeignKey("pokemons.pokedex_id"),
        nullable=True,
    )
    evolution_line_position = Column(String(30), nullable=True)
    origin_region = Column(Integer, nullable=True)
    types = Column(JSON, nullable=True)

    cards = relationship(
        "Card",
        secondary=card_pokemon_association,
        back_populates="pokemons_in_art",
    )

    def __str__(self):
        return self.name

    @validates("types")
    def validate_types(self, _key, value):
        del _key
        if value is None:
            return None
        if not isinstance(value, list) or len(value) > 2:
            raise ValueError("A Pokémon can have at most two types.")
        if any(not isinstance(pokemon_type, str) or not pokemon_type.strip() for pokemon_type in value):
            raise ValueError("Pokémon types must be non-empty text values.")
        return [pokemon_type.strip() for pokemon_type in value]


class Card(Base):
    __tablename__ = "cards"

    id = Column(Integer, primary_key=True, index=True)
    card_type = Column(
        String(16),
        nullable=False,
        default="card",
        server_default="card",
        index=True,
    )
    name = Column(String(100), nullable=False)
    display_name = Column(String(100), nullable=True)
    language = Column(String(30), nullable=True)
    energy_type = Column(String(30), nullable=True)
    energy_types = Column(JSON, nullable=True)
    holo_pattern = Column(String(50), nullable=True)
    variant = synonym("holo_pattern")
    number = Column(String(20), nullable=True)
    number_in_set = synonym("number")
    collection_number = Column(String(20), nullable=True)
    condition = Column(String(30), nullable=True)
    artist = Column(String(100), nullable=True)
    stamp = Column(String(50), nullable=True)
    holo_type = Column(String(50), nullable=True, default=None)
    color = Column(String(30), nullable=True)
    body_text = Column(Text, nullable=True)
    extra_name_text = Column(String(100), nullable=True)
    extra_text_name = synonym("extra_name_text")
    flavor_text = Column(Text, nullable=True)
    rarity = Column(String(50), nullable=True)
    release_year = Column(Integer, nullable=True)
    color_value = Column(JSON, nullable=True)
    front_img = Column(String(255), nullable=True)
    picture_path = synonym("front_img")
    back_img = Column(String(255), nullable=True)
    gallery = Column(JSON, nullable=True, default=list)
    quantity = Column(Integer, default=1)
    value = Column(Float, default=0.0)
    is_acespec = Column(Boolean, nullable=False, default=False, server_default=false())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Foreign Keys
    owner_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    card_set_id = Column(
        Integer,
        ForeignKey("card_sets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    group_id = Column(
        Integer,
        ForeignKey("card_groups.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # Relationships
    owner = relationship("User", back_populates="cards")
    card_set = relationship("CardSet", back_populates="cards")
    group = relationship("CardGroup", back_populates="cards")
    groups = relationship(
        "CardGroup",
        secondary=card_group_association,
        back_populates="member_cards",
    )
    pokemons_in_art = relationship(
        "Pokemon",
        secondary=card_pokemon_association,
        back_populates="cards",
    )

    def __str__(self):
        return self.display_name or self.name

    __mapper_args__ = {
        "polymorphic_on": card_type,
        "polymorphic_identity": "card",
        "with_polymorphic": "*",
    }

    @validates("energy_types")
    def validate_card_energy_types(self, _key, value):
        del _key
        return validate_energy_types(value)

    @validates("gallery")
    def validate_card_gallery(self, _key, value):
        del _key
        if value is None:
            return []
        if not isinstance(value, list) or len(value) > 3:
            raise ValueError("A card gallery can have at most three images.")
        if any(not isinstance(image_path, str) or not image_path.strip() for image_path in value):
            raise ValueError("Card gallery images must be non-empty paths.")
        return [image_path.strip() for image_path in value]


class PokemonCard(Card):
    is_ex = Column(Boolean, nullable=False, default=False, server_default=false())
    is_big_ex = Column(Boolean, nullable=False, default=False, server_default=false())
    is_bigEX = synonym("is_big_ex")
    is_mega = Column(Boolean, nullable=False, default=False, server_default=false())
    is_v = Column(Boolean, nullable=False, default=False, server_default=false())
    is_vmax = Column(Boolean, nullable=False, default=False, server_default=false())
    is_vstar = Column(Boolean, nullable=False, default=False, server_default=false())
    is_delta_species = Column(Boolean, nullable=False, default=False, server_default=false())
    is_team_rocket = Column(Boolean, nullable=False, default=False, server_default=false())
    is_shiny = Column(Boolean, nullable=False, default=False, server_default=false())
    is_radiant = Column(Boolean, nullable=False, default=False, server_default=false())
    is_dark = Column(Boolean, nullable=False, default=False, server_default=false())
    is_light = Column(Boolean, nullable=False, default=False, server_default=false())
    card_owner_id = Column(Integer, nullable=True)
    hp = Column(Integer, nullable=True)
    level = Column(Integer, nullable=True)
    stage = Column(String(30), nullable=True)
    evolves_from = Column(Text, nullable=True)
    evolves_to = Column(Text, nullable=True)
    extra_data = Column(JSON, nullable=True)

    __mapper_args__ = {"polymorphic_identity": "pokemon"}


class TrainerCard(Card):
    is_supporter = Column(Boolean, nullable=False, default=False, server_default=false())
    is_tool = Column(Boolean, nullable=False, default=False, server_default=false())
    is_stadium = Column(Boolean, nullable=False, default=False, server_default=false())
    is_fossil = Column(Boolean, nullable=False, default=False, server_default=false())

    __mapper_args__ = {"polymorphic_identity": "trainer"}


class EnergyCard(Card):
    is_special = Column(Boolean, nullable=False, default=False, server_default=false())
    energies_provided = Column(Integer, nullable=True)

    __mapper_args__ = {"polymorphic_identity": "energy"}
