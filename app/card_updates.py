from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Card


class CardQuantityUpdate(BaseModel):
    quantity: int = Field(ge=1)


class CardValueUpdate(BaseModel):
    value: float = Field(ge=0)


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
