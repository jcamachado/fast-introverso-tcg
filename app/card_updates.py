from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from typing import Optional

from app.models import Card, CardGroup


class CardQuantityUpdate(BaseModel):
    quantity: int = Field(ge=0)


class CardValueUpdate(BaseModel):
    value: float = Field(ge=0)


class CardNameUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=100)


class BulkCardUpdate(BaseModel):
    card_ids: list[int] = Field(min_length=1, max_length=10_000)
    condition: Optional[str] = Field(default=None, max_length=30)
    value: Optional[float] = Field(default=None, ge=0)
    group_id: Optional[int] = Field(default=None, gt=0)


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


async def persist_card_display_name(
    db: AsyncSession,
    card_id: int,
    owner_id: str,
    display_name: str,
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

    normalized_name = display_name.strip()
    if not normalized_name:
        raise HTTPException(
            status_code=422,
            detail="Display name cannot be blank",
        )

    card.display_name = normalized_name
    await db.commit()
    return {
        "name": card.name,
        "display_name": card.display_name,
    }


async def persist_bulk_card_update(
    db: AsyncSession,
    card_ids: list[int],
    owner_id: str,
    *,
    condition: Optional[str] = None,
    value: Optional[float] = None,
    group_id: Optional[int] = None,
):
    unique_ids = list(dict.fromkeys(card_ids))
    if len(unique_ids) != len(card_ids):
        raise HTTPException(
            status_code=422,
            detail="Selected card IDs must be unique.",
        )
    if condition is None and value is None and group_id is None:
        raise HTTPException(
            status_code=422,
            detail="Set a condition, value, or group to update.",
        )

    group = None
    if group_id is not None:
        group_result = await db.execute(
            select(CardGroup).where(
                CardGroup.id == group_id,
                CardGroup.owner_id == owner_id,
            )
        )
        group = group_result.scalar_one_or_none()
        if group is None:
            raise HTTPException(
                status_code=422,
                detail="Choose a valid group.",
            )

    result = await db.execute(
        select(Card)
        .options(selectinload(Card.groups))
        .where(
            Card.id.in_(unique_ids),
            Card.owner_id == owner_id,
        )
    )
    cards = result.scalars().all()
    if len(cards) != len(unique_ids):
        raise HTTPException(
            status_code=404,
            detail="One or more selected cards were not found.",
        )

    for card in cards:
        if condition is not None:
            card.condition = condition
        if value is not None:
            card.value = value
        if group is not None:
            card.group_id = group.id
            if group not in card.groups:
                card.groups.append(group)
    await db.commit()
    return {
        "card_ids": unique_ids,
        "condition": condition,
        "value": value,
        "group_id": group.id if group else None,
        "group_name": group.name if group else None,
        "count": len(cards),
    }
