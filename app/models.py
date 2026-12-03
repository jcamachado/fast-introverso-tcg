# app/models.py
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(80), nullable=True)
    store_name = Column(String(80), nullable=True)
    profile_image_path = Column(String(255), nullable=True)
    instagram_handle = Column(String(30), nullable=True)
    x_handle = Column(String(15), nullable=True)
    is_admin = Column(Boolean, default=False)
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


class CardGroup(Base):
    __tablename__ = "card_groups"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_card_groups_owner_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    description = Column(String(300), nullable=True)
    color = Column(String(7), nullable=False, default="#475569", server_default="#475569")
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", back_populates="card_groups")
    cards = relationship("Card", back_populates="group", passive_deletes=True)

class Card(Base):
    __tablename__ = "cards"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    display_name = Column(String(100), nullable=True)
    language = Column(String(30), nullable=True)
    variant = Column(String(50), nullable=True)
    collection_name = Column(String(50), nullable=True)
    number = Column(String(20), nullable=True)
    collection_number = Column(String(20), nullable=True)
    picture_path = Column(String(255), nullable=True)
    quantity = Column(Integer, default=1)
    value = Column(Float, default=0.0)
    extra_data = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Foreign Keys
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    group_id = Column(
        Integer,
        ForeignKey("card_groups.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # Relationships
    owner = relationship("User", back_populates="cards")
    group = relationship("CardGroup", back_populates="cards")