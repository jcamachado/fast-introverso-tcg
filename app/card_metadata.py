import warnings
from io import BytesIO
from math import atan2, ceil, cos, exp, isfinite, pi, radians, sin, sqrt
from typing import List, Optional, Tuple

from PIL import Image, UnidentifiedImageError


COLOR_VALUE_COLUMNS = 64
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


POKEMON_ENERGY_TYPES = (
    "Colorless",
    "Grass",
    "Fire",
    "Water",
    "Lightning",
    "Psychic",
    "Fighting",
    "Darkness",
    "Metal",
    "Fairy",
    "Dragon",
)
ENERGY_CARD_ENERGY_TYPES = POKEMON_ENERGY_TYPES + ("Rainbow",)
ALL_ENERGY_TYPES = ENERGY_CARD_ENERGY_TYPES


def validate_energy_types(value: Optional[object]) -> Optional[List[str]]:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValueError("Energy types must be a list of energy type names.")
    if len(value) > 2:
        raise ValueError("A card can have at most two energy types.")
    if any(not isinstance(item, str) or item not in ALL_ENERGY_TYPES for item in value):
        raise ValueError("Energy types must be chosen from the available energy types.")
    if len(set(value)) != len(value):
        raise ValueError("Energy types cannot contain duplicates.")
    return value


def parse_energy_types(
    values: object,
    *,
    allow_rainbow: bool = False,
) -> Optional[List[str]]:
    if not isinstance(values, (list, tuple)):
        return None

    cleaned = [
        value.strip()
        for value in values
        if isinstance(value, str) and value.strip()
    ]
    if not cleaned:
        return None

    allowed_types = ENERGY_CARD_ENERGY_TYPES if allow_rainbow else POKEMON_ENERGY_TYPES
    if any(value not in allowed_types for value in cleaned):
        raise ValueError("Energy types must be chosen from the available energy types.")
    return validate_energy_types(cleaned)


def _centered_region_bounds(length: int, proportion: float) -> Tuple[int, int]:
    start = ceil((1 - proportion) * length / 2 - 0.5)
    end = ceil((1 + proportion) * length / 2 - 0.5)
    return max(0, start), min(length, end)


def _pixel_weight(
    x: int,
    y: int,
    width: int,
    height: int,
    edge_x: int,
    edge_y: int,
) -> float:
    inner_x = _centered_region_bounds(width, 0.4)
    center_x = _centered_region_bounds(width, 0.2)
    inner_y = _centered_region_bounds(height, 0.4)
    center_y = _centered_region_bounds(height, 0.2)

    if (
        center_x[0] <= x < center_x[1]
        and center_y[0] <= y < center_y[1]
    ):
        zone_weight = 1.5
    elif (
        inner_x[0] <= x < inner_x[1]
        and inner_y[0] <= y < inner_y[1]
    ):
        zone_weight = 1.0
    elif (
        x < edge_x
        or x >= width - edge_x
        or y < edge_y
        or y >= height - edge_y
    ):
        zone_weight = 0.3
    else:
        zone_weight = 0.6

    return zone_weight * (2 if y < (height + 1) // 2 else 1)


def calculate_color_value(image_bytes: bytes) -> List[List[int]]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
                source_width, source_height = image.size
                rgb_image = image.convert("RGB")
                try:
                    with rgb_image.resize(
                        (COLOR_VALUE_COLUMNS, COLOR_VALUE_COLUMNS),
                        Image.Resampling.BOX,
                    ) as sampled:
                        width, height = sampled.size
                        pixels = sampled.load()
                        edge_x = min(
                            width // 2,
                            max(1, int(10 * width / source_width + 0.5)),
                        )
                        edge_y = min(
                            height // 2,
                            max(1, int(10 * height / source_height + 0.5)),
                        )
                        color_value = []
                        for x in range(width):
                            channel_sums = [0.0, 0.0, 0.0]
                            total_weight = 0.0
                            for y in range(height):
                                weight = _pixel_weight(
                                    x,
                                    y,
                                    width,
                                    height,
                                    edge_x,
                                    edge_y,
                                )
                                pixel = pixels[x, y]
                                for index, channel in enumerate(pixel):
                                    channel_sums[index] += channel * weight
                                total_weight += weight
                            color_value.append([
                                int(channel_sum / total_weight + 0.5)
                                for channel_sum in channel_sums
                            ])
                finally:
                    rgb_image.close()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        UnidentifiedImageError,
        ValueError,
    ) as error:
        raise ValueError("The uploaded image could not be decoded safely.") from error

    return color_value


def _rgb_to_lab(rgb: Tuple[float, float, float]) -> Tuple[float, float, float]:
    channels = []
    for channel in rgb:
        normalized = channel / 255
        channels.append(
            ((normalized + 0.055) / 1.055) ** 2.4
            if normalized > 0.04045
            else normalized / 12.92
        )

    red, green, blue = channels
    x = (red * 0.4124564 + green * 0.3575761 + blue * 0.1804375) / 0.95047
    y = red * 0.2126729 + green * 0.7151522 + blue * 0.0721750
    z = (red * 0.0193339 + green * 0.1191920 + blue * 0.9503041) / 1.08883

    def lab_curve(value: float) -> float:
        return value ** (1 / 3) if value > 0.008856 else 7.787 * value + 16 / 116

    x_curve = lab_curve(x)
    y_curve = lab_curve(y)
    z_curve = lab_curve(z)
    return (
        116 * y_curve - 16,
        500 * (x_curve - y_curve),
        200 * (y_curve - z_curve),
    )


def _delta_e_2000(
    left: Tuple[float, float, float],
    right: Tuple[float, float, float],
) -> float:
    lightness_1, a_1, b_1 = left
    lightness_2, a_2, b_2 = right
    chroma_1 = sqrt(a_1**2 + b_1**2)
    chroma_2 = sqrt(a_2**2 + b_2**2)
    mean_chroma = (chroma_1 + chroma_2) / 2
    mean_chroma_7 = mean_chroma**7
    g = 0.5 * (1 - sqrt(mean_chroma_7 / (mean_chroma_7 + 25**7)))
    adjusted_a_1 = (1 + g) * a_1
    adjusted_a_2 = (1 + g) * a_2
    adjusted_chroma_1 = sqrt(adjusted_a_1**2 + b_1**2)
    adjusted_chroma_2 = sqrt(adjusted_a_2**2 + b_2**2)

    def hue_angle(a_value: float, b_value: float) -> float:
        if a_value == 0 and b_value == 0:
            return 0.0
        return (atan2(b_value, a_value) * 180 / pi) % 360

    hue_1 = hue_angle(adjusted_a_1, b_1)
    hue_2 = hue_angle(adjusted_a_2, b_2)
    delta_lightness = lightness_2 - lightness_1
    delta_chroma = adjusted_chroma_2 - adjusted_chroma_1

    if adjusted_chroma_1 * adjusted_chroma_2 == 0:
        delta_hue_angle = 0.0
    else:
        delta_hue_angle = hue_2 - hue_1
        if delta_hue_angle > 180:
            delta_hue_angle -= 360
        elif delta_hue_angle < -180:
            delta_hue_angle += 360
    delta_hue = 2 * sqrt(adjusted_chroma_1 * adjusted_chroma_2) * sin(
        radians(delta_hue_angle / 2)
    )

    mean_lightness = (lightness_1 + lightness_2) / 2
    mean_adjusted_chroma = (adjusted_chroma_1 + adjusted_chroma_2) / 2
    if adjusted_chroma_1 * adjusted_chroma_2 == 0:
        mean_hue = hue_1 + hue_2
    elif abs(hue_1 - hue_2) <= 180:
        mean_hue = (hue_1 + hue_2) / 2
    elif hue_1 + hue_2 < 360:
        mean_hue = (hue_1 + hue_2 + 360) / 2
    else:
        mean_hue = (hue_1 + hue_2 - 360) / 2

    mean_hue_radians = radians(mean_hue)
    t = (
        1
        - 0.17 * cos(mean_hue_radians - radians(30))
        + 0.24 * cos(2 * mean_hue_radians)
        + 0.32 * cos(3 * mean_hue_radians + radians(6))
        - 0.20 * cos(4 * mean_hue_radians - radians(63))
    )
    delta_theta = 30 * exp(-((mean_hue - 275) / 25) ** 2)
    mean_chroma_7 = mean_adjusted_chroma**7
    rotation_chroma = 2 * sqrt(
        mean_chroma_7 / (mean_chroma_7 + 25**7)
    )
    lightness_scale = 1 + (
        0.015 * (mean_lightness - 50) ** 2
        / sqrt(20 + (mean_lightness - 50) ** 2)
    )
    chroma_scale = 1 + 0.045 * mean_adjusted_chroma
    hue_scale = 1 + 0.015 * mean_adjusted_chroma * t
    rotation_term = -sin(radians(2 * delta_theta)) * rotation_chroma

    normalized_lightness = delta_lightness / lightness_scale
    normalized_chroma = delta_chroma / chroma_scale
    normalized_hue = delta_hue / hue_scale
    return sqrt(max(
        0.0,
        normalized_lightness**2
        + normalized_chroma**2
        + normalized_hue**2
        + rotation_term * normalized_chroma * normalized_hue,
    ))


def _lab_color_value(value: object) -> Optional[List[Tuple[float, float, float]]]:
    if not isinstance(value, (list, tuple)) or len(value) != COLOR_VALUE_COLUMNS:
        return None

    profile = []
    for rgb in value:
        if not isinstance(rgb, (list, tuple)) or len(rgb) != 3:
            return None
        if any(
            type(channel) not in (int, float)
            or not isfinite(channel)
            or not 0 <= channel <= 255
            for channel in rgb
        ):
            return None
        profile.append(_rgb_to_lab(tuple(rgb)))
    return profile


def _column_weight(index: int) -> float:
    inner = _centered_region_bounds(COLOR_VALUE_COLUMNS, 0.4)
    center = _centered_region_bounds(COLOR_VALUE_COLUMNS, 0.2)
    if center[0] <= index < center[1]:
        return 1.5
    if inner[0] <= index < inner[1]:
        return 1.0
    if index < 2 or index >= COLOR_VALUE_COLUMNS - 2:
        return 0.3
    return 0.6


_COLOR_VALUE_COLUMN_WEIGHTS = tuple(
    _column_weight(index) for index in range(COLOR_VALUE_COLUMNS)
)
_COLOR_VALUE_TOTAL_COLUMN_WEIGHT = sum(_COLOR_VALUE_COLUMN_WEIGHTS)


def _color_value_distance(
    left: List[Tuple[float, float, float]],
    right: List[Tuple[float, float, float]],
) -> float:
    weighted_distance = sum(
        _delta_e_2000(left_column, right_column) * weight
        for left_column, right_column, weight in zip(
            left,
            right,
            _COLOR_VALUE_COLUMN_WEIGHTS,
        )
    )
    return weighted_distance / _COLOR_VALUE_TOTAL_COLUMN_WEIGHT


def color_value_proximity(left: object, right: object) -> Optional[float]:
    left_profile = _lab_color_value(left)
    right_profile = _lab_color_value(right)
    if left_profile is None or right_profile is None:
        return None
    return _color_value_distance(left_profile, right_profile)


def order_cards_by_color_proximity(
    cards: List[object],
    descending: bool = False,
) -> List[object]:
    cards_with_profiles = []
    cards_without_profiles = []
    for index, card in enumerate(cards):
        profile = _lab_color_value(getattr(card, "color_value", None))
        if profile is None:
            cards_without_profiles.append((index, card))
        else:
            cards_with_profiles.append((index, card, profile))

    if not cards_with_profiles:
        return [card for _, card in cards_without_profiles]

    cards_with_profiles.sort(
        key=lambda entry: (getattr(entry[1], "id", None) or 0, entry[0])
    )

    def nearest_neighbor_path(start_index: int):
        remaining = [
            index for index in range(len(cards_with_profiles))
            if index != start_index
        ]
        path = [cards_with_profiles[start_index]]
        while remaining:
            current_profile = path[-1][2]
            next_index = min(
                remaining,
                key=lambda index: (
                    _color_value_distance(
                        current_profile,
                        cards_with_profiles[index][2],
                    ),
                    getattr(cards_with_profiles[index][1], "id", None) or 0,
                    cards_with_profiles[index][0],
                ),
            )
            path.append(cards_with_profiles[next_index])
            remaining.remove(next_index)
        return path

    def path_distance(path) -> float:
        return sum(
            _color_value_distance(left[2], right[2])
            for left, right in zip(path, path[1:])
        )

    # Keep the existing ID-based start as the baseline, then try a distant
    # endpoint as a second deterministic start. Pick the shorter path so this
    # cannot make the existing ordering worse.
    ordered_entries = nearest_neighbor_path(0)
    if len(cards_with_profiles) > 2:
        farthest_start = max(
            range(1, len(cards_with_profiles)),
            key=lambda index: (
                _color_value_distance(
                    cards_with_profiles[0][2],
                    cards_with_profiles[index][2],
                ),
                -(getattr(cards_with_profiles[index][1], "id", None) or 0),
                -cards_with_profiles[index][0],
            ),
        )
        alternative_entries = nearest_neighbor_path(farthest_start)
        if path_distance(alternative_entries) < path_distance(ordered_entries):
            ordered_entries = alternative_entries

    ordered_cards = [entry[1] for entry in ordered_entries]

    if descending:
        ordered_cards.reverse()
    ordered_cards.extend(card for _, card in cards_without_profiles)
    return ordered_cards
