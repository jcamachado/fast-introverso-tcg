import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Optional
from urllib.parse import quote


SET_IMAGE_DIRECTORY = (
    Path(__file__).resolve().parent.parent
    / "static"
    / "template-imgs"
    / "set_img"
)

def _normalize_set_name(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).casefold()
    return "".join(character for character in normalized if character.isalnum())


_SET_IMAGE_ALIASES = {
    _normalize_set_name(alias): _normalize_set_name(target)
    for alias, target in {
        "Base": "Base Set",
        "EX Trainer Kit Latias": "EX trainer Kit (Latias)",
        "EX Trainer Kit Latios": "EX trainer Kit (Latios)",
        "EX Trainer Kit 2 Plusle": "EX trainer Kit 2 (Plusle)",
        "EX Trainer Kit 2 Minun": "EX trainer Kit 2 (Minun)",
        "HS—Unleashed": "Unleashed",
        "HS—Undaunted": "Undaunted",
        "HS—Triumphant": "Triumphant",
        "Pokémon Futsal Collection": "Pokémon Futsal 2020",
    }.items()
}


def _set_image_url(filename: Optional[str]) -> Optional[str]:
    if not filename:
        return None
    return (
        "/static/template-imgs/set_img/"
        + quote(filename, safe="")
    )


@lru_cache(maxsize=1)
def _set_image_index() -> dict[str, dict[str, str]]:
    images: dict[str, dict[str, str]] = {}
    if not SET_IMAGE_DIRECTORY.is_dir():
        return images

    for path in SET_IMAGE_DIRECTORY.glob("*.webp"):
        stem = path.stem
        is_icon = stem.endswith(" - icon")
        set_name = stem[:-7] if is_icon else stem
        key = _normalize_set_name(set_name)
        if not key:
            continue
        image_set = images.setdefault(key, {})
        image_set["icon" if is_icon else "logo"] = path.name
    return images


def _set_image_filenames(set_name: Optional[str]) -> dict[str, Optional[str]]:
    normalized_name = _normalize_set_name(str(set_name or ""))
    if not normalized_name:
        return {"logo": None, "icon": None}

    index = _set_image_index()
    image_set = index.get(normalized_name)
    if image_set is None:
        image_set = index.get(_SET_IMAGE_ALIASES.get(normalized_name, ""))

    image_set = image_set or {}
    return {"logo": image_set.get("logo"), "icon": image_set.get("icon")}


def set_image_urls(set_name: Optional[str]) -> dict[str, Optional[str]]:
    """Resolve downloaded set artwork URLs without using user text as a path."""
    filenames = _set_image_filenames(set_name)
    return {
        "logo": _set_image_url(filenames["logo"]),
        "icon": _set_image_url(filenames["icon"]),
    }


def set_image_paths(set_name: Optional[str]) -> dict[str, Optional[Path]]:
    """Resolve local image files for server-side grid rendering."""
    filenames = _set_image_filenames(set_name)
    return {
        image_type: SET_IMAGE_DIRECTORY / filename if filename else None
        for image_type, filename in filenames.items()
    }


def refresh_set_image_index() -> None:
    """Clear the cached filenames after the local set image catalog changes."""
    _set_image_index.cache_clear()
