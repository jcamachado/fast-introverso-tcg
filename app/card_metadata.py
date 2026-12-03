import re
import warnings
from io import BytesIO
from typing import List, Optional

from PIL import Image, ImageStat, UnidentifiedImageError


CARD_CONDITIONS = (
    "Very Damaged, DD",
    "Damaged, D",
    "Highly Played, HP",
    "Mildly Played, MP",
    "Softly Played, SP",
    "Near Mint, NM",
    "Mint, M",
)


def parse_card_condition(value: Optional[str]) -> Optional[str]:
    condition = (value or "").strip()
    if not condition:
        return None
    if condition not in CARD_CONDITIONS:
        raise ValueError("Choose one of the available card conditions.")
    return condition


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


def average_image_color(image_bytes: bytes) -> str:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
                channel_averages = ImageStat.Stat(image.convert("RGB")).mean
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        UnidentifiedImageError,
        ValueError,
    ) as error:
        raise ValueError("The uploaded image could not be decoded safely.") from error

    return "#" + "".join(
        f"{int(channel_average + 0.5):02X}"
        for channel_average in channel_averages
    )
