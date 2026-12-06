"""Dependency-free specimen defaults and validation."""
DEFAULT_SIZES = [12, 16, 24, 32, 48]
DEFAULT_TEXTS = [
    "返回 营地 装备与辐射：检查弹药、药品和撤离地点。",
    "返回 營地 裝備與輻射：檢查彈藥、藥品和撤離地點。",
    "脱出地点、装備を確認。ひらがな カタカナ 漢字。",
    "장비와 탄약을 확인하세요. 가나다라 마바사 아자차카타파하.",
    "AVATAR To WA  ffi fl  Ammo is running low.  0123456789  7.62×39 mm",
    "ÀÁÂÄÅ Ç Éé Èè Ññ Öö Üü Ÿÿ  € × ÷ … — “Medkit”  Hx0g pqjy",
]


def _settings(settings: dict | None) -> tuple[list[int], list[str]]:
    settings = {} if settings is None else settings
    if not isinstance(settings, dict) or set(settings) - {"sizes", "texts"}:
        raise ValueError("specimen accepts only sizes and texts")
    sizes = settings.get("sizes", DEFAULT_SIZES)
    texts = settings.get("texts", DEFAULT_TEXTS)
    if (not isinstance(sizes, list) or not sizes
            or any(type(size) is not int or not 1 <= size <= 256 for size in sizes)):
        raise ValueError("specimen sizes must be a nonempty list of integers from 1 to 256")
    if (not isinstance(texts, list) or not texts
            or any(not isinstance(text, str) or not text.strip() for text in texts)):
        raise ValueError("specimen texts must be a nonempty list of nonempty strings")
    return list(dict.fromkeys(sizes)), texts

