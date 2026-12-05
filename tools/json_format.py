"""Readable generated JSON: inline short arrays and scalar-only objects."""
from __future__ import annotations

import json
from typing import Any


def format_json(value: Any, width: int = 120) -> str:
    """Format JSON data with string object keys, two-space indents and final LF.

    Width is a soft limit: strings and individual scalar values are never split.
    JSON escaping and number encoding remain the standard encoder's job.
    """
    def encode(item: Any) -> str:
        return json.dumps(item, ensure_ascii=False, allow_nan=False, separators=(", ", ": "))

    def scalar(item: Any) -> bool:
        return not isinstance(item, (dict, list))

    def render(item: Any, depth: int, column: int) -> str:
        indent = "  " * depth
        child_indent = indent + "  "
        if isinstance(item, dict):
            if any(not isinstance(key, str) for key in item):
                raise TypeError("Generated JSON object keys must be strings")
            if not item:
                return "{}"
            if all(scalar(child) for child in item.values()):
                inline = encode(item)
                if column + len(inline) <= width:
                    return inline
            rows = []
            for key, child in item.items():
                prefix = child_indent + encode(key) + ": "
                rows.append(prefix + render(child, depth + 1, len(prefix)))
            return "{\n" + ",\n".join(rows) + "\n" + indent + "}"
        if isinstance(item, list):
            inline = encode(item)
            if not item or column + len(inline) <= width:
                return inline
            if all(scalar(child) for child in item):
                rows, line = [], child_indent
                for index, child in enumerate(item):
                    token = encode(child) + ("," if index + 1 < len(item) else "")
                    candidate = line + (" " if line != child_indent else "") + token
                    if line != child_indent and len(candidate) > width:
                        rows.append(line)
                        line = child_indent + token
                    else:
                        line = candidate
                rows.append(line)
                return "[\n" + "\n".join(rows) + "\n" + indent + "]"
            rows = [child_indent + render(child, depth + 1, len(child_indent)) for child in item]
            return "[\n" + ",\n".join(rows) + "\n" + indent + "]"
        return encode(item)

    return render(value, 0, 0) + "\n"
