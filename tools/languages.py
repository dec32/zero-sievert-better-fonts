"""Fixed font routing for the game's language IDs; no translation-mod aliases."""

CJK_LANGUAGES = ("chinese_simplified", "chinese_traditional", "japanese", "korean")


def font_policy(language_id: str) -> tuple[str, str]:
    if not isinstance(language_id, str) or not language_id:
        raise ValueError("Language ID must be a nonempty string")
    region = {"chinese_simplified": "sc", "japanese": "jp", "korean": "kr"}.get(language_id, "tc")
    return region, "cjk" if language_id in CJK_LANGUAGES else "lgc"


def config_key(language_id: str) -> str:
    font_policy(language_id)  # Reject empty or nonstring IDs consistently.
    return language_id if language_id in CJK_LANGUAGES else "default"
