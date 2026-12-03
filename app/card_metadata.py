import re
from typing import List, Optional


def validate_energy_type_ids(value: Optional[object]) -> Optional[List[int]]:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValueError("Energy type IDs must be a list of unique positive integers.")
    if any(type(item) is not int or item <= 0 for item in value):
        raise ValueError("Energy type IDs must be positive integers.")
    if len(set(value)) != len(value):
        raise ValueError("Energy type IDs cannot contain duplicates.")
    return value


def parse_energy_types(value: Optional[str]) -> Optional[List[int]]:
    if value is None or not value.strip():
        return None

    entries = [entry.strip() for entry in value.split(",")]
    if any(not entry for entry in entries):
        raise ValueError("Enter energy type IDs separated by commas.")
    try:
        energy_type_ids = [int(entry) for entry in entries]
    except ValueError as error:
        raise ValueError("Energy type IDs must be positive integers.") from error
    return validate_energy_type_ids(energy_type_ids)


def parse_average_color(value: Optional[str]) -> Optional[str]:
    color = (value or "").strip()
    if not color:
        return None
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        raise ValueError("Average color must be a hexadecimal color in #RRGGBB format.")
    return color.upper()
