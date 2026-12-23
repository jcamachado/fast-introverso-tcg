from dataclasses import dataclass
from enum import Enum


class GridStyle(str, Enum):
    SANDY_GROUP = "sandy_group"
    DOTAMENGO = "dotamengo"


@dataclass(frozen=True)
class GridStylePalette:
    page_top: str
    page_bottom: str
    card_background: str
    card_text: str
    header_text: str
    frame: str
    frame_accent: str
    crack: str


GRID_STYLE_PALETTES = {
    GridStyle.SANDY_GROUP: GridStylePalette(
        page_top="#f4f6fa",
        page_bottom="#e5eaf3",
        card_background="#f4f6fb",
        card_text="#6c7484",
        header_text="#1f2937",
        frame="#704323",
        frame_accent="#b78352",
        crack="#402516",
    ),
    GridStyle.DOTAMENGO: GridStylePalette(
        page_top="#09090b",
        page_bottom="#27080e",
        card_background="#170d10",
        card_text="#f3dfe2",
        header_text="#fff4f5",
        frame="#a90e24",
        frame_accent="#f02c43",
        crack="#100b0d",
    ),
}


def normalize_grid_style(value: object) -> GridStyle:
    try:
        return GridStyle(value)
    except (TypeError, ValueError):
        return GridStyle.SANDY_GROUP
