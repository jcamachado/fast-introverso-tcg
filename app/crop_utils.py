import os
import re
from typing import NamedTuple, Optional

from app.pokedex import POKEDEX_BY_ID, normalize_pokemon_name


class CardFilenameMetadata(NamedTuple):
    name: str
    number: Optional[str] = None
    total: Optional[str] = None
    price: Optional[str] = None

    @property
    def value(self) -> Optional[str]:
        return self.price


_CARD_FILENAME_PATTERN = re.compile(
    r"^(?P<name>.+?)[\s_]*(?P<number>\d+)\s*[_-]\s*(?P<total>\d+)"
    r"(?:[\s_]+(?P<price>\d+(?:[.,]\d+)?))?$"
)
_CARD_FILENAME_NUMBER_PATTERN = re.compile(
    r"^(?P<name>.+?)[\s_]+(?P<number>\d+)$"
)
_TIMESTAMP_PREFIX_PATTERN = re.compile(r"^\d{8}[_-]\d{6}[_-]")
_COPY_SUFFIX_PATTERN = re.compile(r"\s*\(\d+\)$")
_CARD_NAME_WORD_PATTERN = re.compile(
    r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’][A-Za-zÀ-ÖØ-öø-ÿ]+)?"
)
_LOWERCASE_CARD_NAME_WORDS = {
    "a", "an", "and", "at", "da", "das", "de", "del", "do", "dos",
    "for", "in", "la", "le", "of", "on", "or", "the", "to", "van", "von",
}


_FILENAME_EXTENSION_PATTERN = re.compile(
    r"\.[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*$"
)


def _filename_stem(filename: str) -> str:
    basename = os.path.basename(str(filename or "").replace("\\", "/"))
    # Only strip an actual extension-like suffix so names such as
    # "Mr. Mime 25-110" (without an extension) keep the ". Mime" part.
    return _FILENAME_EXTENSION_PATTERN.sub("", basename)


def _pokemon_lookup_key(name: str) -> str:
    normalized = re.sub(r"[.'’_\-:/]+", " ", normalize_pokemon_name(name))
    return re.sub(r"\s+", " ", normalized).strip()


def _title_case_card_name_word(word: str) -> str:
    return _CARD_NAME_WORD_PATTERN.sub(
        lambda match: match.group(0)[:1].upper()
        + match.group(0)[1:].lower(),
        word,
    )


def _build_pokemon_name_entries() -> list[tuple[str, str]]:
    canonical_by_key: dict[str, str] = {}
    for pokemon_name in POKEDEX_BY_ID.values():
        key = _pokemon_lookup_key(pokemon_name)
        if key and key not in canonical_by_key:
            canonical_by_key[key] = pokemon_name
    return sorted(
        canonical_by_key.items(),
        key=lambda entry: len(entry[0]),
        reverse=True,
    )


_POKEMON_NAME_ENTRIES = _build_pokemon_name_entries()
_POKEMON_CANONICAL_BY_KEY = dict(_POKEMON_NAME_ENTRIES)


def _matches_known_pokemon(name: str) -> bool:
    spaced_name = re.sub(r"\s+", " ", str(name or "").replace("_", " ")).strip()
    if not spaced_name:
        return False
    if _pokemon_lookup_key(spaced_name) in _POKEMON_CANONICAL_BY_KEY:
        return True

    words = spaced_name.split()
    for index in range(len(words)):
        for key, _ in _POKEMON_NAME_ENTRIES:
            entry_words = key.split()
            if index + len(entry_words) > len(words):
                continue
            candidate_key = " ".join(
                _pokemon_lookup_key(word)
                for word in words[index:index + len(entry_words)]
            )
            if candidate_key == key:
                return True
    return False


def format_detected_card_name(name: str) -> str:
    spaced_name = re.sub(r"\s+", " ", str(name or "").replace("_", " ")).strip()
    full_key = _pokemon_lookup_key(spaced_name)
    if full_key in _POKEMON_CANONICAL_BY_KEY:
        return _POKEMON_CANONICAL_BY_KEY[full_key]

    words = spaced_name.split()
    formatted_words: list[str] = []
    index = 0
    while index < len(words):
        matched_entry = None
        for key, canonical in _POKEMON_NAME_ENTRIES:
            entry_words = key.split()
            if index + len(entry_words) > len(words):
                continue
            candidate_key = " ".join(
                _pokemon_lookup_key(word)
                for word in words[index:index + len(entry_words)]
            )
            if candidate_key == key:
                matched_entry = (key, canonical)
                break
        if matched_entry:
            formatted_words.append(matched_entry[1])
            index += len(matched_entry[0].split())
            continue

        word = words[index]
        lower_word = word.casefold()
        if formatted_words and lower_word in _LOWERCASE_CARD_NAME_WORDS:
            formatted_words.append(lower_word)
        else:
            formatted_words.append(_title_case_card_name_word(word))
        index += 1
    return " ".join(formatted_words)


def parse_card_filename(filename: str) -> Optional[CardFilenameMetadata]:
    stem = _filename_stem(filename)
    stem = _COPY_SUFFIX_PATTERN.sub("", stem)
    stem = _TIMESTAMP_PREFIX_PATTERN.sub("", stem)
    stem = re.sub(r"[–—]", "-", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    if not stem:
        return None

    match = _CARD_FILENAME_PATTERN.match(stem)
    if match is not None:
        raw_name = match.group("name").strip()
        if not raw_name:
            return None
        price = match.group("price")
        if price is not None:
            price = price.replace(",", ".")
        return CardFilenameMetadata(
            name=format_detected_card_name(raw_name),
            number=match.group("number"),
            total=match.group("total"),
            price=price,
        )

    number_match = _CARD_FILENAME_NUMBER_PATTERN.match(stem)
    if number_match is not None:
        raw_name = number_match.group("name").strip()
        if raw_name and _matches_known_pokemon(raw_name):
            return CardFilenameMetadata(
                name=format_detected_card_name(raw_name),
                number=number_match.group("number"),
            )
        return None

    if _matches_known_pokemon(stem):
        return CardFilenameMetadata(name=format_detected_card_name(stem))
    return None


def card_name_from_filename(filename: str) -> str:
    basename = os.path.basename(filename.replace("\\", "/"))
    name = _filename_stem(basename)
    name = "".join(character for character in name if character.isprintable()).strip()
    if not name:
        raise ValueError("An image filename is required to name the card.")
    return name[:100]


def is_jpeg_upload(content_type: Optional[str], content: bytes) -> bool:
    return content_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff")


def card_image_extension(content_type: Optional[str], content: bytes) -> str:
    if content_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content_type == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if (
        content_type == "image/webp"
        and len(content) >= 12
        and content[:4] == b"RIFF"
        and content[8:12] == b"WEBP"
    ):
        return ".webp"
    raise ValueError("Choose a valid JPEG, PNG, or WebP image.")
