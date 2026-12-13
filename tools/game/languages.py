"""Fixed font routing for the game's language IDs; no translation-mod aliases."""

CJK_LANGUAGES = ("chinese_simplified", "chinese_traditional", "japanese")
REGIONAL_LANGUAGES = (*CJK_LANGUAGES, "korean")
FONT_REGIONS = ("sc", "tc", "jp", "kr", "lgc")


def font_policy(language_id: str) -> tuple[str, str]:
    if not isinstance(language_id, str) or not language_id:
        raise ValueError("Language ID must be a nonempty string")
    region = {"chinese_simplified": "sc", "chinese_traditional": "tc",
              "japanese": "jp", "korean": "kr"}.get(language_id, "lgc")
    # Regional proportions are baked into the family at build time.
    return region, "lgc"


def config_key(language_id: str) -> str:
    font_policy(language_id)  # Reject empty or nonstring IDs consistently.
    return language_id if language_id in REGIONAL_LANGUAGES else "default"
