from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Card


class CardQuantityUpdate(BaseModel):
    quantity: int = Field(ge=0)


class CardValueUpdate(BaseModel):
    value: float = Field(ge=0)


class CardNameUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


async def persist_card_quantity(
    db: AsyncSession,
    card_id: int,
    owner_id: int,
    quantity: int,
):
    result = await db.execute(
        select(Card).where(
            Card.id == card_id,
            Card.owner_id == owner_id,
        )
    )
    card = result.scalar_one_or_none()
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    card.quantity = quantity
    await db.commit()
    return {"quantity": card.quantity}


async def persist_card_value(
    db: AsyncSession,
    card_id: int,
    owner_id: int,
    value: float,
):
    result = await db.execute(
        select(Card).where(
            Card.id == card_id,
            Card.owner_id == owner_id,
        )
    )
    card = result.scalar_one_or_none()
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    card.value = value
    await db.commit()
    return {"value": card.value}


async def persist_card_name(
    db: AsyncSession,
    card_id: int,
    owner_id: str,
    name: str,
):
    result = await db.execute(
        select(Card).where(
            Card.id == card_id,
            Card.owner_id == owner_id,
        )
    )
    card = result.scalar_one_or_none()
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    normalized_name = name.strip()
    if not normalized_name:
        raise HTTPException(status_code=422, detail="Card name cannot be blank")

    card.name = normalized_name
    if not card.display_name:
        card.display_name = normalized_name
    await db.commit()
    return {
        "name": card.name,
        "display_name": card.display_name,
    }
