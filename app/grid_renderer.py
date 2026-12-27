import math
import random
import unicodedata
import warnings
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

from app.grid_styles import (
    GridStyle,
    GridStylePalette,
    GRID_STYLE_PALETTES,
    normalize_grid_style,
)


MAX_CARD_IMAGE_PIXELS = 60_000_000
MAX_GRID_DIMENSION = 16_000
MAX_GRID_PIXELS = 60_000_000
MAX_CELL_WIDTH = 4_096
MIN_CELL_WIDTH = 48
BASE_CELL_WIDTH = 320
CARD_HEIGHT_RATIO = 1.4
DETAILS_HEIGHT_RATIO = 112 / BASE_CELL_WIDTH
MAX_CARDS_WITH_DETAILS = 25


@dataclass(frozen=True)
class GridCard:
    name: str
    quantity: int
    image_path: Optional[Path]
    has_image: bool
    condition: Optional[str] = None
    price: Optional[float] = None
    number: Optional[str] = None
    language: Optional[str] = None
    set_logo_path: Optional[Path] = None
    holo_type: Optional[str] = None
    holo_pattern: Optional[str] = None


@dataclass(frozen=True)
class GridRenderResult:
    image: Image.Image
    columns: int
    rows: int
    failed_image_count: int


class GridTooLargeError(Exception):
    def __init__(self) -> None:
        super().__init__("Too many cards to fit in one grid.")


CONDITION_MARKS = {
    "Very Damaged, DD": ("DD", "#8B0000", "#000000"),
    "Damaged, D": ("D", "#FF0000", "#000000"),
    "Highly Played, HP": ("HP", "#FFA500", "#000000"),
    "Mildly Played, MP": ("MP", "#FFFF00", "#404040"),
    "Softly Played, SP": ("SP", "#006400", "#FFFFFF"),
    "Near Mint, NM": ("NM", "#90EE90", "#FFFFFF"),
    "Mint, M": ("M", "#0000FF", "#FFD700"),
}


@dataclass(frozen=True)
class _HeaderLayout:
    padding: int
    avatar_size: int
    text_x: int
    description_font: ImageFont.ImageFont
    description_line_height: int
    description_lines: List[str]
    detail_font: ImageFont.ImageFont
    detail_line_height: int
    detail_lines: List[str]
    header_height: int


@dataclass(frozen=True)
class _GridLayout:
    columns: int
    rows: int
    cell_width: int
    cell_height: int
    card_image_height: int
    show_card_details: bool
    gap: int
    side_border: int
    card_border: int
    width: int
    height: int
    header: _HeaderLayout
    scale: float


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    font_name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    font_paths = (
        Path("/usr/share/fonts/truetype/dejavu") / font_name,
        Path("/usr/share/fonts/truetype/liberation2")
        / ("LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf"),
    )
    for path in font_paths:
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size=max(1, size))
            except OSError:
                continue
    return ImageFont.load_default(size=max(1, size))


def _text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    bounds = draw.textbbox((0, 0), text, font=font)
    return bounds[2] - bounds[0]


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
) -> List[str]:
    lines: List[str] = []
    line = ""
    for word in text.strip().split():
        if _text_width(draw, word, font) > max_width:
            if line:
                lines.append(line)
                line = ""
            segment = ""
            for character in word:
                candidate = segment + character
                if segment and _text_width(draw, candidate, font) > max_width:
                    lines.append(segment)
                    segment = character
                else:
                    segment = candidate
            line = segment
            continue

        candidate = f"{line} {word}" if line else word
        if line and _text_width(draw, candidate, font) > max_width:
            lines.append(line)
            line = word
        else:
            line = candidate

    if line:
        lines.append(line)
    return lines


def _header_layout(
    draw: ImageDraw.ImageDraw,
    width: int,
    side_border: int,
    scale: float,
    description: str,
    store_name: str,
    instagram_handle: str,
    x_handle: str,
    grid_language: str,
) -> _HeaderLayout:
    padding = side_border + round(18 * scale)
    avatar_size = max(1, round(128 * scale))
    text_x = padding + avatar_size + round(16 * scale)
    text_width = max(1, round((width - text_x - padding) / 1.1))
    description_size = max(
        round(22 * scale),
        min(round(64 * scale), round(text_width / 10)),
    )
    description_font = _font(description_size, bold=True)
    description_lines = (
        _wrap_text(draw, description, description_font, text_width)
        if description
        else []
    )
    description_line_height = max(1, round(description_size * 1.25))

    details = []
    if store_name:
        store_label = "Store" if grid_language == "en" else "Lojinha"
        details.append(f"{store_label}: {store_name}")
    if instagram_handle:
        details.append(f"Instagram: @{instagram_handle}")
    if x_handle:
        details.append(f"X: @{x_handle}")
    detail_size = max(1, round(22 * scale))
    detail_font = _font(detail_size)
    detail_lines = [
        line
        for detail in details
        for line in _wrap_text(draw, detail, detail_font, text_width)
    ]
    detail_line_height = max(1, round(30 * scale))
    description_height = len(description_lines) * description_line_height
    detail_spacing = round(16 * scale) if description_lines and detail_lines else 0
    text_height = (
        description_height
        + detail_spacing
        + len(detail_lines) * detail_line_height
    )
    header_height = padding + max(avatar_size, text_height) + padding
    return _HeaderLayout(
        padding=padding,
        avatar_size=avatar_size,
        text_x=text_x,
        description_font=description_font,
        description_line_height=description_line_height,
        description_lines=description_lines,
        detail_font=detail_font,
        detail_line_height=detail_line_height,
        detail_lines=detail_lines,
        header_height=header_height,
    )


def _layout_for(
    card_count: int,
    cell_width: int,
    description: str,
    store_name: str,
    instagram_handle: str,
    x_handle: str,
    grid_language: str,
    show_card_details: bool,
    grid_style: GridStyle = GridStyle.SANDY_GROUP,
) -> _GridLayout:
    scale = cell_width / BASE_CELL_WIDTH
    columns = math.ceil(math.sqrt(card_count))
    rows = math.ceil(card_count / columns)
    gap = max(1, round(16 * scale))
    if grid_style is GridStyle.DOTAMENGO:
        side_border = max(1, round(14 * scale))
        card_border = max(1, round(15 * scale))
    else:
        side_border = max(1, round(9 * scale))
        card_border = max(1, round(6 * scale))
    card_image_height = round(cell_width * CARD_HEIGHT_RATIO)
    details_height = (
        round(cell_width * DETAILS_HEIGHT_RATIO)
        if show_card_details
        else 0
    )
    cell_height = card_image_height + details_height
    grid_width = columns * cell_width + (columns + 1) * gap
    width = grid_width + 2 * side_border
    measure_image = Image.new("RGB", (1, 1))
    try:
        header = _header_layout(
            ImageDraw.Draw(measure_image),
            width,
            side_border,
            scale,
            description,
            store_name,
            instagram_handle,
            x_handle,
            grid_language,
        )
    finally:
        measure_image.close()
    height = header.header_height + rows * cell_height + (rows + 1) * gap
    return _GridLayout(
        columns=columns,
        rows=rows,
        cell_width=cell_width,
        cell_height=cell_height,
        card_image_height=card_image_height,
        show_card_details=show_card_details,
        gap=gap,
        side_border=side_border,
        card_border=card_border,
        width=width,
        height=height,
        header=header,
        scale=scale,
    )


def _fit_layout(
    card_count: int,
    target_cell_width: int,
    description: str,
    store_name: str,
    instagram_handle: str,
    x_handle: str,
    grid_language: str,
    show_card_details: bool,
    grid_style: GridStyle = GridStyle.SANDY_GROUP,
) -> _GridLayout:
    low = MIN_CELL_WIDTH
    high = target_cell_width
    best: Optional[_GridLayout] = None
    while low <= high:
        cell_width = (low + high) // 2
        layout = _layout_for(
            card_count,
            cell_width,
            description,
            store_name,
            instagram_handle,
            x_handle,
            grid_language,
            show_card_details,
            grid_style,
        )
        if (
            layout.width <= MAX_GRID_DIMENSION
            and layout.height <= MAX_GRID_DIMENSION
            and layout.width * layout.height <= MAX_GRID_PIXELS
        ):
            best = layout
            low = cell_width + 1
        else:
            high = cell_width - 1
    if best is None:
        raise GridTooLargeError()
    return best


def _read_image_size(path: Path) -> Optional[Tuple[int, int]]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                if image.width * image.height > MAX_CARD_IMAGE_PIXELS:
                    return None
                return image.size
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError,
    ):
        return None


def _load_image(
    path: Optional[Path],
    max_size: Optional[Tuple[int, int]] = None,
) -> Optional[Image.Image]:
    if path is None:
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as source:
                if source.width * source.height > MAX_CARD_IMAGE_PIXELS:
                    return None
                if max_size is not None:
                    source.draft("RGB", max_size)
                image = ImageOps.exif_transpose(source)
                try:
                    if max_size is not None:
                        image.thumbnail(max_size, Image.Resampling.LANCZOS)
                    image.load()
                    return image.convert("RGBA")
                finally:
                    image.close()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError,
    ):
        return None


def _safe_rgb(color: Optional[str], fallback: str) -> Tuple[int, int, int]:
    try:
        return ImageColor.getrgb(color or fallback)[:3]
    except (TypeError, ValueError):
        return ImageColor.getrgb(fallback)[:3]


def _draw_cracked_frame(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    width: int,
    height: int,
    border: int,
    seed: int,
    palette: GridStylePalette,
) -> None:
    if border <= 1:
        return
    rng = random.Random(seed)
    crack_width = max(2, round(border * 0.23))
    highlight_width = max(1, round(crack_width * 0.45))
    edges = (
        ("horizontal", x, y, width, border),
        ("horizontal", x, y + height - border, width, border),
        ("vertical", x, y, height, border),
        ("vertical", x + width - border, y, height, border),
    )
    for direction, edge_x, edge_y, length, thickness in edges:
        if length <= thickness * 2:
            continue
        segments = max(1, min(5, round(length / max(30, border * 5))))
        usable_length = max(1, length - thickness * 2.1)
        for segment_index in range(segments):
            position = (
                thickness
                + usable_length
                * (segment_index + 0.35 + rng.random() * 0.3)
                / segments
            )
            points = []
            for point_index in range(5):
                along = position + point_index * thickness * 0.15
                across = thickness * (0.18 + rng.random() * 0.64)
                if direction == "horizontal":
                    points.append((round(edge_x + along), round(edge_y + across)))
                else:
                    points.append((round(edge_x + across), round(edge_y + along)))
            draw.line(
                points,
                fill=palette.frame_accent,
                width=crack_width,
                joint="curve",
            )
            draw.line(
                points[1:],
                fill=palette.crack,
                width=highlight_width,
                joint="curve",
            )

        branch_position = thickness + rng.random() * max(1, length - thickness * 2)
        if direction == "horizontal":
            branch_start = (round(edge_x + branch_position), round(edge_y + thickness * 0.5))
            branch_end = (
                round(edge_x + branch_position + rng.choice((-1, 1)) * thickness * 0.9),
                round(edge_y + thickness * 0.95),
            )
        else:
            branch_start = (round(edge_x + thickness * 0.5), round(edge_y + branch_position))
            branch_end = (
                round(edge_x + thickness * 0.95),
                round(edge_y + branch_position + rng.choice((-1, 1)) * thickness * 0.9),
            )
        draw.line(
            (branch_start, branch_end),
            fill=palette.frame_accent,
            width=crack_width,
        )


def _draw_backdrop(image: Image.Image, palette: GridStylePalette) -> None:
    top = _safe_rgb(palette.page_top, "#f4f6fa")
    bottom = _safe_rgb(palette.page_bottom, "#e5eaf3")
    draw = ImageDraw.Draw(image)
    for y in range(image.height):
        amount = y / max(1, image.height - 1)
        color = tuple(
            round(top[channel] + (bottom[channel] - top[channel]) * amount)
            for channel in range(3)
        )
        draw.line((0, y, image.width, y), fill=color)


def _draw_avatar(
    canvas: Image.Image,
    avatar_image: Optional[Image.Image],
    initials: str,
    x: int,
    y: int,
    size: int,
    scale: float,
    opacity: float = 1,
) -> None:
    size = max(1, size)
    ring = max(1, round(7 * scale))
    inner_size = max(1, size - ring * 2)
    avatar = Image.new("RGBA", (size, size), (181, 197, 229, 255))
    mask = Image.new("L", (inner_size, inner_size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, inner_size - 1, inner_size - 1), fill=255)
    if avatar_image is not None:
        crop = ImageOps.fit(
            avatar_image,
            (inner_size, inner_size),
            method=Image.Resampling.LANCZOS,
        )
        avatar.paste(crop, (ring, ring), mask)
        crop.close()
    else:
        draw = ImageDraw.Draw(avatar)
        draw.ellipse(
            (ring, ring, ring + inner_size - 1, ring + inner_size - 1),
            fill=(232, 237, 255, 255),
        )
        font = _font(max(1, round(size * 0.38)), bold=True)
        draw.text(
            (size / 2, size / 2),
            initials or "?",
            font=font,
            fill=(49, 87, 213, 255),
            anchor="mm",
        )

    glaze = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glaze_draw = ImageDraw.Draw(glaze)
    glaze_draw.ellipse(
        (ring, ring, size - ring - 1, size - ring - 1),
        fill=(255, 255, 255, 28),
    )
    glaze_draw.ellipse(
        (
            size * 0.2,
            size * 0.08,
            size * 0.82,
            size * 0.32,
        ),
        fill=(255, 255, 255, 80),
    )
    avatar.alpha_composite(glaze)
    ImageDraw.Draw(avatar).ellipse(
        (0, 0, size - 1, size - 1),
        outline=(255, 255, 255, 230),
        width=max(1, round(scale)),
    )
    if opacity < 1:
        avatar.putalpha(
            avatar.getchannel("A").point(lambda alpha: round(alpha * opacity))
        )
    canvas.paste(avatar, (x, y), avatar)
    avatar.close()
    mask.close()
    glaze.close()


@lru_cache(maxsize=32)
def _wood_gradient(width: int, height: int, reverse: bool = False) -> Image.Image:
    stops = (
        ((112, 67, 34), (168, 117, 69), (89, 53, 31))
        if reverse
        else ((89, 53, 31), (168, 117, 69), (112, 67, 34))
    )
    pixels = bytearray()
    for x in range(width):
        position = x / max(1, width - 1)
        if position <= 0.5:
            start, end, amount = stops[0], stops[1], position * 2
        else:
            start, end, amount = stops[1], stops[2], (position - 0.5) * 2
        pixels.extend(
            round(start[channel] + (end[channel] - start[channel]) * amount)
            for channel in range(3)
        )
    strip = Image.frombytes("RGB", (width, 1), bytes(pixels))
    return strip.resize((width, height), Image.Resampling.BILINEAR)


def _draw_wood_frame(
    image: Image.Image,
    x: int,
    y: int,
    width: int,
    height: int,
    border: int,
) -> None:
    top = _wood_gradient(width, border)
    side = _wood_gradient(border, height)
    right = _wood_gradient(border, height, reverse=True)
    image.paste(top, (x, y))
    image.paste(top, (x, y + height - border))
    image.paste(side, (x, y))
    image.paste(right, (x + width - border, y))
    draw = ImageDraw.Draw(image)
    highlight = (255, 225, 180, 76)
    shadow = (45, 25, 12, 56)
    draw.line((x + 3, y + 1, x + width - 4, y + 1), fill=highlight, width=1)
    draw.line(
        (x + border - 1, y, x + border - 1, y + height),
        fill=shadow,
        width=1,
    )
    draw.line(
        (x + width - border, y, x + width - border, y + height),
        fill=shadow,
        width=1,
    )


def _draw_dotamengo_card_frame(
    image: Image.Image,
    width: int,
    height: int,
    border: int,
    seed: int,
    palette: GridStylePalette,
) -> None:
    if border <= 0:
        return
    draw = ImageDraw.Draw(image)
    dark = _safe_rgb(palette.crack, "#100b0d")
    accent = _safe_rgb(palette.frame, "#a90e24")
    draw.rectangle((0, 0, width - 1, height - 1), outline=accent, width=border)
    inset = max(1, round(border * 0.18))
    draw.rectangle(
        (inset, inset, width - inset - 1, height - inset - 1),
        outline=dark,
        width=max(1, round(border * 0.12)),
    )
    _draw_cracked_frame(
        draw,
        0,
        0,
        width,
        height,
        border,
        seed,
        palette,
    )


def _draw_side_borders(image: Image.Image, layout: _GridLayout) -> None:
    side = layout.side_border
    height = layout.height
    left = _wood_gradient(side, height)
    right = _wood_gradient(side, height, reverse=True)
    image.paste(left, (0, 0))
    image.paste(right, (layout.width - side, 0))
    draw = ImageDraw.Draw(image)
    draw.line((3, 0, 3, height), fill=(255, 225, 180, 76), width=1)
    draw.line((side - 1, 0, side - 1, height), fill=(45, 25, 12, 56), width=1)
    draw.line(
        (layout.width - side, 0, layout.width - side, height),
        fill=(45, 25, 12, 56),
        width=1,
    )


def _draw_dotamengo_side_borders(
    image: Image.Image,
    layout: _GridLayout,
    palette: GridStylePalette,
) -> None:
    side = layout.side_border
    if side <= 0:
        return
    draw = ImageDraw.Draw(image)
    base_color = _safe_rgb(palette.frame, "#100b0d")
    draw.rectangle((0, 0, side - 1, layout.height - 1), fill=base_color)
    draw.rectangle(
        (layout.width - side, 0, layout.width - 1, layout.height - 1),
        fill=base_color,
    )
    _draw_cracked_frame(
        draw,
        0,
        0,
        side,
        layout.height,
        side,
        seed=17,
        palette=palette,
    )
    _draw_cracked_frame(
        draw,
        layout.width - side,
        0,
        side,
        layout.height,
        side,
        seed=29,
        palette=palette,
    )


def _draw_header(
    image: Image.Image,
    layout: _GridLayout,
    profile_name: str,
    text_color: Tuple[int, int, int],
    avatar_image: Optional[Image.Image],
    palette: GridStylePalette,
    grid_style: GridStyle,
) -> None:
    header = layout.header
    draw = ImageDraw.Draw(image)
    y = header.padding
    for line in header.description_lines:
        draw.text(
            (
                header.text_x + round(2 * layout.scale),
                y + round(3 * layout.scale),
            ),
            line,
            font=header.description_font,
            fill=(
                palette.card_text
                if grid_style is GridStyle.DOTAMENGO
                else "#536176"
            ),
            stroke_width=max(1, round(2 * layout.scale)),
            stroke_fill=(
                palette.card_text
                if grid_style is GridStyle.DOTAMENGO
                else "#536176"
            ),
        )
        draw.text(
            (header.text_x, y),
            line,
            font=header.description_font,
            fill=text_color,
            stroke_width=max(1, round(2 * layout.scale)),
            stroke_fill=palette.page_top,
        )
        y += header.description_line_height

    if header.description_lines and header.detail_lines:
        y += round(16 * layout.scale)
    for line in header.detail_lines:
        draw.text(
            (header.text_x + round(layout.scale), y + round(2 * layout.scale)),
            line,
            font=header.detail_font,
            fill=(
                palette.card_text
                if grid_style is GridStyle.DOTAMENGO
                else "#68758a"
            ),
        )
        draw.text(
            (header.text_x, y),
            line,
            font=header.detail_font,
            fill=text_color,
            stroke_width=max(1, round(layout.scale)),
            stroke_fill=palette.page_top,
        )
        y += header.detail_line_height

    initial = profile_name.strip()[:1].upper() or "?"
    _draw_avatar(
        image,
        avatar_image,
        initial,
        header.padding,
        header.padding,
        header.avatar_size,
        layout.scale,
    )


def _draw_placeholder(
    image: Image.Image,
    name: str,
    width: int,
    height: int,
    background: Tuple[int, int, int],
    text_color: Tuple[int, int, int],
    scale: float,
    grid_language: str,
) -> None:
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, height - 1), fill=background)
    name_font = _font(max(1, round(16 * scale)), bold=True)
    detail_font = _font(max(1, round(14 * scale)))
    max_width = max(1, width - round(24 * scale))
    name_lines = _wrap_text(draw, name, name_font, max_width)
    name_line_height = max(1, round(20 * scale))
    detail_line_height = max(1, round(18 * scale))
    text_height = len(name_lines) * name_line_height + detail_line_height
    y = max(0, (height - text_height) // 2)
    for line in name_lines:
        draw.text(
            (width // 2 + round(2 * scale), y + round(2 * scale)),
            line,
            font=name_font,
            fill="#526078",
            anchor="mt",
        )
        draw.text(
            (width // 2, y),
            line,
            font=name_font,
            fill=text_color,
            stroke_width=max(1, round(scale)),
            stroke_fill=background,
            anchor="mt",
        )
        y += name_line_height
    draw.text(
        (width // 2 + round(scale), y + round(scale)),
        "No image" if grid_language == "en" else "Sem imagem",
        font=detail_font,
        fill="#526078",
        anchor="mt",
    )
    draw.text(
        (width // 2, y),
        "No image" if grid_language == "en" else "Sem imagem",
        font=detail_font,
        fill=text_color,
        anchor="mt",
    )


def _draw_condition_mark(
    canvas: Image.Image,
    condition: Optional[str],
    x: int,
    y: int,
    layout: _GridLayout,
) -> None:
    mark = CONDITION_MARKS.get(condition or "")
    if mark is None:
        return

    text, fill, border = mark
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (
            x + layout.cell_width // 2 + max(1, round(2 * layout.scale)),
            y + round(layout.card_image_height * 0.8) + max(1, round(2 * layout.scale)),
        ),
        text,
        font=_font(max(1, round(34 * layout.scale)), bold=True),
        fill="#111827",
        stroke_width=max(1, round(4 * layout.scale)),
        stroke_fill="#111827",
        anchor="mm",
    )
    draw.text(
        (x + layout.cell_width // 2, y + round(layout.card_image_height * 0.8)),
        text,
        font=_font(max(1, round(34 * layout.scale)), bold=True),
        fill=fill,
        stroke_width=max(1, round(3 * layout.scale)),
        stroke_fill=border,
        anchor="mm",
    )


def is_portuguese_card_language(language: Optional[str]) -> bool:
    normalized = unicodedata.normalize("NFD", language or "")
    normalized = "".join(
        character
        for character in normalized
        if unicodedata.category(character) != "Mn"
    )
    normalized = " ".join(
        normalized.casefold().replace("_", "-").split()
    )
    return normalized in {
        "pt",
        "pt-br",
        "portuguese",
        "portugues",
        "portuguese (brazil)",
        "portugues (brasil)",
        "brazilian portuguese",
    }


def _fit_grid_detail_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
) -> str:
    if _text_width(draw, text, font) <= max_width:
        return text
    fitted = text
    while fitted and _text_width(draw, f"{fitted}…", font) > max_width:
        fitted = fitted[:-1]
    return f"{fitted}…" if fitted != text else text


def _format_grid_price(value: Optional[float], grid_language: str) -> str:
    try:
        price = float(value) if value is not None else None
    except (TypeError, ValueError):
        price = None
    if price is None or not math.isfinite(price):
        price_text = "N/A"
    else:
        price_text = f"{price:,.2f}"
        price_text = price_text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    price_label = "Price" if grid_language == "en" else "Preço"
    return f"{price_label}: R$ {price_text}"


def _fit_grid_font_size(
    draw: ImageDraw.ImageDraw,
    text: str,
    *,
    bold: bool,
    starting_size: int,
    max_width: int,
    minimum_size: int = 8,
) -> ImageFont.ImageFont:
    size = max(minimum_size, starting_size)
    while size > minimum_size:
        font = _font(size, bold=bold)
        if _text_width(draw, text, font) <= max_width:
            return font
        size -= 1
    return _font(size, bold=bold)


def _draw_grid_card_details(
    canvas: Image.Image,
    card: GridCard,
    x: int,
    y: int,
    layout: _GridLayout,
    card_text_color: Tuple[int, int, int],
    grid_language: str,
    grid_style: GridStyle,
    set_logo: Optional[Image.Image],
) -> None:
    if not layout.show_card_details:
        return

    scale = layout.scale
    language = "en" if grid_language == "en" else "pt-BR"
    name_label = "Card" if language == "en" else "Carta"
    details = [{
        "text": f"{name_label}: {card.name or 'N/A'}",
        "font_size": max(11, round(16 * scale)),
        "bold": True,
        "outlined": False,
        "kind": "name",
    }]

    details.append({
        "text": _format_grid_price(card.price, language),
        "font_size": max(15, round(34 * scale)),
        "bold": True,
        "outlined": True,
        "kind": "price",
    })
    number_label = "Number" if language == "en" else "Número"
    details.append({
        "text": f"{number_label}: {card.number or 'N/A'}",
        "font_size": max(11, round(16 * scale)),
        "bold": False,
        "outlined": False,
        "kind": "detail",
    })
    holo_details = " · ".join(
        detail for detail in (card.holo_type, card.holo_pattern) if detail
    )
    if holo_details:
        details.append({
            "text": f"Holo: {holo_details}",
            "font_size": max(10, round(14 * scale)),
            "bold": False,
            "outlined": False,
            "kind": "detail",
        })

    draw = ImageDraw.Draw(canvas)
    plaque_inset = max(4, round(8 * scale))
    text_x = x + plaque_inset
    text_right = x + layout.cell_width - plaque_inset
    plaque_top = y + layout.card_image_height
    plaque_height = layout.cell_height - layout.card_image_height
    logo = set_logo
    logo_width = 0
    logo_height = 0
    if logo is not None:
        logo_gap = max(6, round(8 * scale))
        logo_width = logo.width
        logo_height = logo.height
        logo_x = text_right - logo_width
        logo_y = plaque_top + plaque_height - logo_height - max(4, round(5 * scale))
        canvas.paste(logo, (logo_x, logo_y), logo)
    full_text_width = max(1, text_right - text_x)
    name_text_width = max(
        1,
        full_text_width - logo_width - (max(5, round(7 * scale)) if logo else 0),
    )
    text_y = plaque_top + max(4, round(6 * scale))
    for index, detail in enumerate(details):
        detail_max_width = name_text_width if detail["kind"] == "name" else full_text_width
        font = _fit_grid_font_size(
            draw,
            detail["text"],
            bold=detail["bold"],
            starting_size=detail["font_size"],
            max_width=detail_max_width,
            minimum_size=1 if detail["kind"] == "price" else 8,
        )
        fitted = (
            _fit_grid_detail_text(draw, detail["text"], font, detail_max_width)
            if detail["kind"] == "name"
            else detail["text"]
        )
        text_options = {
            "font": font,
            "anchor": "lt",
            "fill": (
                "#fff4f5"
                if detail["outlined"] and grid_style is GridStyle.DOTAMENGO
                else "#111827" if detail["outlined"] else card_text_color
            ),
        }
        if detail["outlined"]:
            text_options.update({
                "stroke_width": max(1, round(3 * scale)),
                "stroke_fill": (
                    "#a90e24"
                    if grid_style is GridStyle.DOTAMENGO
                    else "#ffffff"
                ),
            })
        if (
            detail["kind"] != "name"
            and _text_width(draw, fitted, font) > detail_max_width
        ):
            stroke_width = text_options.get("stroke_width", 0)
            bbox = draw.textbbox(
                (0, 0),
                fitted,
                font=font,
                stroke_width=stroke_width,
                anchor="lt",
            )
            text_layer = Image.new(
                "RGBA",
                (max(1, bbox[2] - bbox[0]), max(1, bbox[3] - bbox[1])),
                (0, 0, 0, 0),
            )
            text_layer_draw = ImageDraw.Draw(text_layer)
            text_layer_draw.text(
                (-bbox[0], -bbox[1]),
                fitted,
                **text_options,
            )
            compressed = text_layer.resize(
                (max(1, detail_max_width), text_layer.height),
                Image.Resampling.LANCZOS,
            )
            canvas.paste(compressed, (text_x, text_y), compressed)
            compressed.close()
            text_layer.close()
            row_height = max(14, round(font.size * 1.18))
            text_y += row_height + (
                max(2, round(2 * scale)) if index == 0 else 0
            )
            continue
        draw.text((text_x, text_y), fitted, **text_options)
        row_height = max(14, round(font.size * 1.18))
        if index == 0:
            row_height = max(row_height, logo_height)
        text_y += row_height + (max(2, round(2 * scale)) if index == 0 else 0)


def _draw_grid_card(
    canvas: Image.Image,
    card: GridCard,
    index: int,
    layout: _GridLayout,
    card_background: Tuple[int, int, int],
    card_text_color: Tuple[int, int, int],
    avatar_image: Optional[Image.Image],
    profile_name: str,
    grid_language: str,
    grid_style: GridStyle,
    palette: GridStylePalette,
    set_logo: Optional[Image.Image],
) -> bool:
    x = (
        layout.side_border
        + layout.gap
        + (index % layout.columns) * (layout.cell_width + layout.gap)
    )
    y = (
        layout.header.header_height
        + layout.gap
        + (index // layout.columns) * (layout.cell_height + layout.gap)
    )
    shadow = ImageDraw.Draw(canvas)
    shadow_offset = max(2, round(6 * layout.scale))
    shadow.rounded_rectangle(
        (
            x + shadow_offset,
            y + shadow_offset,
            x + layout.cell_width + shadow_offset - 1,
            y + layout.cell_height + shadow_offset - 1,
        ),
        radius=max(2, round(8 * layout.scale)),
            fill="#24080e" if grid_style is GridStyle.DOTAMENGO else "#c6cedb",
    )
    tile = Image.new(
        "RGBA",
        (layout.cell_width, layout.cell_height),
        (*card_background, 255),
    )
    source = _load_image(
        card.image_path,
        (layout.cell_width, layout.card_image_height),
    )
    failed_image = card.has_image and source is None
    if source is not None:
        scale = min(
            layout.cell_width / source.width,
            layout.cell_height / source.height,
        )
        resized_size = (
            max(1, round(source.width * scale)),
            max(1, round(source.height * scale)),
        )
        card_image = source.resize(resized_size, Image.Resampling.LANCZOS)
        tile.alpha_composite(
            card_image,
            (
                (layout.cell_width - resized_size[0]) // 2,
                (layout.cell_height - resized_size[1]) // 2,
            ),
        )
        card_image.close()
        source.close()
    else:
        _draw_placeholder(
            tile,
            "" if is_portuguese_card_language(card.language) else card.name,
            layout.cell_width,
            layout.card_image_height,
            card_background,
            card_text_color,
            layout.scale,
            grid_language,
        )

    if grid_style is GridStyle.DOTAMENGO:
        _draw_dotamengo_card_frame(
            tile,
            layout.cell_width,
            layout.card_image_height,
            layout.card_border,
            seed=index + 1,
            palette=palette,
        )
    else:
        _draw_wood_frame(
            tile,
            0,
            0,
            layout.cell_width,
            layout.card_image_height,
            layout.card_border,
        )
    if card.quantity == 0:
        tile.putalpha(
            tile.getchannel("A").point(lambda alpha: round(alpha * 0.3))
        )
        canvas.paste(tile, (x, y), tile)
        watermark_size = round(layout.card_image_height * 0.4)
        _draw_avatar(
            canvas,
            avatar_image,
            profile_name.strip()[:1].upper() or "?",
            x + (layout.cell_width - watermark_size) // 2,
            y + (layout.card_image_height - watermark_size) // 2,
            watermark_size,
            layout.scale,
            opacity=0.5,
        )
    else:
        canvas.paste(tile, (x, y))
        portrait_size = min(
            round(52 * layout.scale),
            layout.cell_width - 2 * layout.card_border - round(8 * layout.scale),
            layout.card_image_height - 2 * layout.card_border - round(8 * layout.scale),
        )
        inset = min(
            round(8 * layout.scale),
            max(
                0,
                (layout.cell_width - 2 * layout.card_border - portrait_size) // 2,
            ),
        )
        watermark_x = x + layout.cell_width - layout.card_border - portrait_size - inset
        watermark_y = y + layout.card_border + inset
        _draw_avatar(
            canvas,
            avatar_image,
            profile_name.strip()[:1].upper() or "?",
            watermark_x,
            watermark_y,
            portrait_size,
            layout.scale,
            opacity=0.3,
        )

        if card.quantity > 1:
            draw = ImageDraw.Draw(canvas)
            font = _font(max(1, round(portrait_size * 0.68)), bold=True)
            text = f"x{card.quantity}"
            center_x = watermark_x + portrait_size // 2
            text_y = watermark_y + portrait_size + round(2 * layout.scale)
            draw.text(
                (
                    center_x + max(1, round(2 * layout.scale)),
                    text_y + max(1, round(2 * layout.scale)),
                ),
                text,
                font=font,
                fill="#111827",
                stroke_width=max(1, round(2 * layout.scale)),
                stroke_fill="#111827",
                anchor="mt",
            )
            draw.text(
                (center_x, text_y),
                text,
                font=font,
                fill="#dc2626",
                stroke_width=max(2, round(2 * layout.scale)),
                stroke_fill="#ffffff",
                anchor="mt",
            )
    _draw_condition_mark(canvas, card.condition, x, y, layout)
    _draw_grid_card_details(
        canvas,
        card,
        x,
        y,
        layout,
        card_text_color,
        grid_language,
        grid_style,
        set_logo,
    )
    tile.close()
    return failed_image


def create_card_grid(
    cards: List[GridCard],
    *,
    description: str = "",
    store_name: str = "",
    instagram_handle: str = "",
    x_handle: str = "",
    profile_name: str = "",
    avatar_path: Optional[Path] = None,
    background_color: Optional[str] = None,
    text_color: Optional[str] = None,
    grid_language: str = "pt-BR",
    grid_style: str = GridStyle.SANDY_GROUP.value,
) -> GridRenderResult:
    if not cards:
        raise ValueError("Select at least one card to create a grid.")

    grid_language = "en" if grid_language == "en" else "pt-BR"
    selected_style = normalize_grid_style(grid_style)
    palette = GRID_STYLE_PALETTES[selected_style]
    available_widths = [
        size[0]
        for card in cards
        if card.image_path is not None
        for size in [_read_image_size(card.image_path)]
        if size is not None
    ]
    target_cell_width = min(
        MAX_CELL_WIDTH,
        max(BASE_CELL_WIDTH, max(available_widths, default=BASE_CELL_WIDTH)),
    )
    layout = _fit_layout(
        len(cards),
        target_cell_width,
        description,
        store_name,
        instagram_handle,
        x_handle,
        grid_language,
        len(cards) <= MAX_CARDS_WITH_DETAILS,
        selected_style,
    )
    page_background = _safe_rgb(palette.page_top, "#e9edf4")
    card_background = _safe_rgb(
        palette.card_background
        if selected_style is GridStyle.DOTAMENGO
        else background_color or palette.card_background,
        "#f4f6fb",
    )
    card_text_color = _safe_rgb(
        palette.card_text
        if selected_style is GridStyle.DOTAMENGO
        else text_color or palette.card_text,
        "#6c7484",
    )
    header_text_color = _safe_rgb(
        palette.header_text
        if selected_style is GridStyle.DOTAMENGO
        else text_color or palette.header_text,
        "#1f2937",
    )
    canvas = Image.new("RGB", (layout.width, layout.height), page_background)
    _draw_backdrop(canvas, palette)
    avatar_size = max(
        layout.header.avatar_size,
        round(layout.cell_height * 0.4),
        round(52 * layout.scale),
    )
    avatar_image = _load_image(avatar_path, (avatar_size, avatar_size))
    set_logo_images: dict[Path, Image.Image] = {}
    render_completed = False
    try:
        plaque_height = layout.cell_height - layout.card_image_height
        logo_max_size = (
            max(1, round(layout.cell_width * 0.26)),
            max(1, round(plaque_height * 0.42)),
        )
        for logo_path in {
            card.set_logo_path
            for card in cards
            if card.set_logo_path is not None
        }:
            logo = _load_image(logo_path, logo_max_size)
            if logo is not None:
                set_logo_images[logo_path] = logo

        _draw_header(
            canvas,
            layout,
            profile_name,
            header_text_color,
            avatar_image,
            palette,
            selected_style,
        )
        failed_image_count = 0
        for index, card in enumerate(cards):
            if _draw_grid_card(
                canvas,
                card,
                index,
                layout,
                card_background,
                card_text_color,
                avatar_image,
                profile_name,
                grid_language,
                selected_style,
                palette,
                set_logo_images.get(card.set_logo_path),
            ):
                failed_image_count += 1
        if selected_style is GridStyle.DOTAMENGO:
            _draw_dotamengo_side_borders(canvas, layout, palette)
        else:
            _draw_side_borders(canvas, layout)
        result = GridRenderResult(
            image=canvas,
            columns=layout.columns,
            rows=layout.rows,
            failed_image_count=failed_image_count,
        )
        render_completed = True
        return result
    finally:
        if not render_completed:
            canvas.close()
        if avatar_image is not None:
            avatar_image.close()
        for logo_image in set_logo_images.values():
            logo_image.close()
