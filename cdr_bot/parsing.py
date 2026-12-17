"""Small parsers for values found in PBX exports."""

from __future__ import annotations

import re

_ANGLE = re.compile(r"<([^<>]+)>")
_SQUARE = re.compile(r"\[(\d+)\]")
_CHANNEL = re.compile(r"^(?:SIP|PJSIP|IAX2|DAHDI|Local)/([^-@/]+)", re.IGNORECASE)


def extract_extension(text: object) -> str:
    """Pull the extension out of the ways PBXs write a caller.

    '"Anna" <1001>' -> '1001', 'Anna [1001]' -> '1001', 'PJSIP/1001-0000002a' -> '1001',
    and a bare '1001' stays as it is.
    """
    value = str(text if text is not None else "").strip()
    for pattern in (_ANGLE, _SQUARE, _CHANNEL):
        match = pattern.search(value)
        if match:
            return match.group(1).strip()
    return value


def parse_duration(value: object) -> int:
    """Seconds from '205', '205.7', '3:25' (m:s), '00:03:25' (h:m:s) or ''. Unreadable -> 0."""
    if value is None:
        return 0
    text = str(value).strip()
    if not text or text.lower() in ("nan", "none", "nat"):
        return 0
    try:
        if ":" in text:
            parts = [int(float(p)) for p in text.split(":")]
            if len(parts) == 3:
                seconds = parts[0] * 3600 + parts[1] * 60 + parts[2]
            elif len(parts) == 2:
                seconds = parts[0] * 60 + parts[1]
            else:
                return 0
        else:
            seconds = int(float(text.replace(",", ".")))
    except ValueError:
        return 0
    return max(seconds, 0)


def format_duration(seconds: float) -> str:
    """'3661' -> '1ч 1м 1с'; shorter forms when hours or minutes are zero."""
    seconds = max(int(seconds), 0)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}ч {minutes}м {secs}с"
    if minutes:
        return f"{minutes}м {secs}с"
    return f"{secs}с"
