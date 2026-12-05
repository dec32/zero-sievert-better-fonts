"""Fixed font routing for the game's language IDs; no translation-mod aliases."""

PROFILE_VARIANTS = (("sc", "cjk"), ("jp", "cjk"), ("tc", "cjk"), ("tc", "lgc"))
CJK_LANGUAGES = frozenset({"chinese_simplified", "chinese_traditional", "japanese", "korean"})


def font_policy(language_id: str) -> tuple[str, str]:
    if not isinstance(language_id, str) or not language_id:
        raise ValueError("Language ID must be a nonempty string")
    region = "sc" if language_id == "chinese_simplified" else "jp" if language_id == "japanese" else "tc"
    return region, "cjk" if language_id in CJK_LANGUAGES else "lgc"


def profile_key(language_id: str) -> str:
    return "_".join(font_policy(language_id))
