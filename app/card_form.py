from dataclasses import dataclass
from math import isfinite
from typing import Optional

from fastapi import HTTPException

from app.card_metadata import parse_card_condition, parse_energy_types


@dataclass(frozen=True)
class ParsedCardForm:
    value: float
    release_year: Optional[int]
    card_owner_id: Optional[int]
    rarity: Optional[str]
    hp: Optional[int]
    level: Optional[int]
    energies_provided: Optional[int]
    energy_types: Optional[list[str]]
    condition: Optional[str]


def parse_optional_form_int(
    value: object,
    field_name: str,
    minimum: Optional[int] = None,
) -> Optional[int]:
    if not isinstance(value, (str, int)) or (
        isinstance(value, str) and not value.strip()
    ):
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


def parse_form_float(
    value: object,
    field_name: str,
    *,
    default: float = 0.0,
    minimum: Optional[float] = None,
) -> float:
    if value is None or (
        isinstance(value, str) and not value.strip()
    ):
        return default
    if not isinstance(value, (str, int, float)):
        return default
    try:
        parsed_value = float(value)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} must be a number.",
        ) from error
    if not isfinite(parsed_value):
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} must be a finite number.",
        )
    if minimum is not None and parsed_value < minimum:
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} must be at least {minimum}.",
        )
    return parsed_value


def clean_optional_form_text(value: object) -> Optional[str]:
    if not isinstance(value, str):
        return None
    return value.strip() or None


def parse_energies_provided(value: object) -> Optional[int]:
    if not isinstance(value, str) or not value.strip():
        return None
    energies_provided = parse_optional_form_int(
        value,
        "Energies provided",
        minimum=0,
    )
    if energies_provided is not None and energies_provided > 255:
        raise HTTPException(
            status_code=422,
            detail="Energies provided must fit in one byte (0–255).",
        )
    return energies_provided


def parse_card_form_values(
    *,
    value: object,
    release_year: object,
    card_owner_id: object,
    rarity: object,
    hp: object,
    level: object,
    energies_provided: object,
    energy_type_1: object,
    energy_type_2: object,
    condition: object,
    allow_rainbow: bool = False,
) -> ParsedCardForm:
    try:
        energy_types = parse_energy_types(
            [energy_type_1, energy_type_2],
            allow_rainbow=allow_rainbow,
        )
        normalized_condition = parse_card_condition(
            condition if isinstance(condition, str) else None
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    return ParsedCardForm(
        value=parse_form_float(value, "Value", minimum=0),
        release_year=parse_optional_form_int(release_year, "Release year"),
        card_owner_id=parse_optional_form_int(
            card_owner_id,
            "Card owner ID",
            minimum=1,
        ),
        rarity=clean_optional_form_text(rarity),
        hp=parse_optional_form_int(hp, "HP"),
        level=parse_optional_form_int(level, "Level"),
        energies_provided=parse_energies_provided(energies_provided),
        energy_types=energy_types,
        condition=normalized_condition,
    )


def build_shared_card_fields(
    parsed: ParsedCardForm,
    *,
    display_name: object,
    language: object,
    energy_type: object,
    color: object,
    body_text: object,
    extra_name_text: object,
    extra_text_name: object,
    flavor_text: object,
    artist: object,
    stamp: object,
    holo_type: object,
    holo_pattern: object,
    number_in_set: object,
    number: object,
    collection_number: object,
    quantity: int,
    card_set: object,
    group_id: Optional[int],
) -> dict[str, object]:
    fields: dict[str, object] = {
        "display_name": clean_optional_form_text(display_name),
        "language": clean_optional_form_text(language),
        "energy_type": clean_optional_form_text(energy_type),
        "color": clean_optional_form_text(color),
        "body_text": clean_optional_form_text(body_text),
        "extra_name_text": (
            clean_optional_form_text(extra_name_text)
            or clean_optional_form_text(extra_text_name)
        ),
        "flavor_text": clean_optional_form_text(flavor_text),
        "condition": parsed.condition,
        "artist": clean_optional_form_text(artist),
        "stamp": clean_optional_form_text(stamp),
        "holo_type": clean_optional_form_text(holo_type),
        "rarity": parsed.rarity,
        "release_year": parsed.release_year,
        "card_set": card_set,
        "holo_pattern": (
            clean_optional_form_text(holo_pattern)
            if clean_optional_form_text(holo_type)
            else None
        ),
        "number": clean_optional_form_text(number_in_set)
        or clean_optional_form_text(number),
        "quantity": quantity,
        "value": parsed.value,
        "group_id": group_id,
    }
    if collection_number is not None:
        fields["collection_number"] = clean_optional_form_text(collection_number)
    return fields
