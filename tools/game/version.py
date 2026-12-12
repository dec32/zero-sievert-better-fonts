"""Read the game version label from bundled modding documentation, without a runner."""
import re
from pathlib import Path

CORE_VERSION = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'


def installed_version(game: Path) -> str | None:
    document = game / 'Modding Documentation/Start.html'
    if not document.is_file() and game.name.casefold() == 'vm':
        document = game.parent / 'Modding Documentation/Start.html'
    if not document.is_file():
        return None
    labels = re.findall(r'<span\b[^>]*\bclass=[\"\']version[\"\'][^>]*>(.*?)</span>',
                        document.read_text(encoding='utf-8-sig'), re.S | re.I)
    versions = set()
    for label in labels:
        match = re.search(r'\bGame\s+(' + CORE_VERSION + r')(?=\s|[<·]|$)', label)
        if match:
            versions.add(match[1])
        elif re.search(r'\bGame\s+', label):
            raise ValueError(f'Unrecognized game version label in {document}')
    if len(versions) > 1:
        raise ValueError(f'Conflicting game version labels in {document}')
    return next(iter(versions), None)
