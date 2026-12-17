import re
import unicodedata
from typing import Optional, Sequence


# Inclusive National Pokédex ranges by generation. Hisui has no independent
# National Pokédex range; Hisuian cards are resolved from their printed name.
POKEDEX_GENERATION_RANGES = (
    (1, 151, 1),
    (152, 251, 2),
    (252, 386, 3),
    (387, 493, 4),
    (494, 649, 5),
    (650, 721, 6),
    (722, 809, 7),
    (810, 905, 8),
    (906, 1025, 9),
)

POKEDEX_GENERATION_BY_ID = {
    pokedex_id: generation
    for first_id, last_id, generation in POKEDEX_GENERATION_RANGES
    for pokedex_id in range(first_id, last_id + 1)
}

# Generation 10 exists, but neither a region name nor National Pokédex range
# has been released yet.
GENERATION_REGION_NAMES = {
    1: "Kanto",
    2: "Johto",
    3: "Hoenn",
    4: "Sinnoh",
    5: "Unova",
    6: "Kalos",
    7: "Alola",
    8: "Galar",
    9: "Paldea",
    10: None,
}

POKEMON_REGION_FILTER_OPTIONS = (
    "Kanto",
    "Johto",
    "Hoenn",
    "Sinnoh",
    "Unova",
    "Kalos",
    "Alola",
    "Galar",
    "Hisui",
    "Paldea",
)

REGION_NAME_ALIASES = {
    "kanto": "Kanto",
    "kantonian": "Kanto",
    "johto": "Johto",
    "johtonian": "Johto",
    "hoenn": "Hoenn",
    "hoennian": "Hoenn",
    "sinnoh": "Sinnoh",
    "sinnohan": "Sinnoh",
    "unova": "Unova",
    "unovan": "Unova",
    "kalos": "Kalos",
    "kalosian": "Kalos",
    "alola": "Alola",
    "alolan": "Alola",
    "galar": "Galar",
    "galarian": "Galar",
    "hisui": "Hisui",
    "hisuian": "Hisui",
    "paldea": "Paldea",
    "paldean": "Paldea",
}

_REGION_PATTERNS = tuple(
    (
        re.compile(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"),
        region_name,
    )
    for alias, region_name in sorted(
        REGION_NAME_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    )
)


def generation_for_pokedex_id(pokedex_id: Optional[int]) -> Optional[int]:
    if pokedex_id is None:
        return None
    return POKEDEX_GENERATION_BY_ID.get(pokedex_id)


def _normalize_region_text(value: Optional[str]) -> str:
    normalized = unicodedata.normalize("NFKD", value or "")
    return "".join(character for character in normalized if not unicodedata.combining(character)).casefold()


def region_from_text(value: Optional[str]) -> Optional[str]:
    normalized = _normalize_region_text(value)
    if not normalized:
        return None
    matches = {
        region_name
        for pattern, region_name in _REGION_PATTERNS
        if pattern.search(normalized)
    }
    return next(iter(matches)) if len(matches) == 1 else None


def _format_region(region_name: str, generation: Optional[int]) -> str:
    if generation is None:
        return region_name
    return f"{region_name} (Generation {generation})"


def origin_region_details_for_card(
    *,
    card_type: str,
    name: Optional[str],
    extra_name_text: Optional[str],
    pokemons: Sequence[object],
) -> Optional[tuple[Optional[str], Optional[int]]]:
    if card_type != "pokemon" or len(pokemons) != 1:
        return None

    pokemon = pokemons[0]
    for card_text in (name, extra_name_text):
        explicit_region = region_from_text(card_text)
        if explicit_region:
            explicit_generation = next(
                (
                    generation
                    for generation, region_name in GENERATION_REGION_NAMES.items()
                    if region_name == explicit_region
                ),
                None,
            )
            return explicit_region, explicit_generation

    generation = getattr(pokemon, "origin_region", None)
    if generation is None:
        generation = generation_for_pokedex_id(
            getattr(pokemon, "pokedex_id", None)
        )
    if generation is None:
        return None
    region_name = GENERATION_REGION_NAMES.get(generation)
    return region_name, generation


def origin_region_for_card(
    *,
    card_type: str,
    name: Optional[str],
    extra_name_text: Optional[str],
    pokemons: Sequence[object],
) -> Optional[str]:
    details = origin_region_details_for_card(
        card_type=card_type,
        name=name,
        extra_name_text=extra_name_text,
        pokemons=pokemons,
    )
    if details is None:
        return None
    region_name, generation = details
    if region_name is None:
        return f"Generation {generation}" if generation == 10 else None
    return _format_region(region_name, generation)


def origin_region_name_for_card(
    *,
    card_type: str,
    name: Optional[str],
    extra_name_text: Optional[str],
    pokemons: Sequence[object],
) -> Optional[str]:
    details = origin_region_details_for_card(
        card_type=card_type,
        name=name,
        extra_name_text=extra_name_text,
        pokemons=pokemons,
    )
    return details[0] if details else None
