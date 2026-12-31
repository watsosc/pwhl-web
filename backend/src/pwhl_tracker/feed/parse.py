"""Low-level helpers for the quirks of HockeyTech feed payloads.

The feed is loose with types: numbers arrive as strings, booleans as "0"/"1",
times as "MM:SS", and tabular views share a ``[{sections: [{data: [{row, prop}]}]}]``
envelope. Everything here is pure and side-effect free.
"""

import json
import re
from collections.abc import Iterator
from datetime import date, datetime
from typing import Any

_JSONP_RE = re.compile(r"^\s*[A-Za-z_$][\w$.]*\((.*)\)\s*;?\s*$", re.DOTALL)
_CLINCH_RE = re.compile(r"^\s*([a-z]{1,2})\s+-\s+(.+)$")


def unwrap_jsonp(text: str) -> Any:
    """Decode a feed response that may be bare JSON, ``( ... )`` or ``callback( ... )``."""
    body = text.strip()
    match = _JSONP_RE.match(body)
    if match:
        body = match.group(1)
    elif body.startswith("(") and body.endswith(")"):
        body = body[1:-1]
    return json.loads(body)


def to_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None if value is None else int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = str(value).strip()
    if text in ("", "-", "null"):
        return None
    try:
        return int(text)
    except ValueError:
        try:
            return int(float(text))
        except ValueError:
            return None


def to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().rstrip("%")
    if text in ("", "-", "null"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("1", "true", "yes", "y")


def to_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def clock_to_seconds(value: Any) -> int | None:
    """Convert "MM:SS" or "HH:MM:SS" (as used by the scorebar clock) to seconds."""
    text = to_str(value)
    if text is None:
        return None
    parts = text.split(":")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return None
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return None


def to_date(value: Any) -> date | None:
    text = to_str(value)
    if text is None or text.startswith("0000"):
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def to_datetime(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp. Naive values are returned naive (caller decides tz)."""
    text = to_str(value)
    if text is None or text.startswith("0000"):
        return None
    try:
        return datetime.fromisoformat(text.replace(" ", "T"))
    except ValueError:
        return None


def split_clinch_marker(name: str) -> tuple[str | None, str]:
    """Split standings names like ``"x - Boston Fleet"`` into (``"x"``, ``"Boston Fleet"``)."""
    match = _CLINCH_RE.match(name or "")
    if match:
        return match.group(1), match.group(2).strip()
    return None, (name or "").strip()


def iter_section_rows(payload: Any) -> Iterator[tuple[int, str, dict[str, Any], dict[str, Any]]]:
    """Yield ``(section_index, section_title, row, prop)`` from a tabular statview payload."""
    if not isinstance(payload, list):
        return
    for block in payload:
        if not isinstance(block, dict):
            continue
        for index, section in enumerate(block.get("sections") or []):
            title = section.get("title") or ""
            for item in section.get("data") or []:
                if isinstance(item, dict):
                    yield index, title, item.get("row") or {}, item.get("prop") or {}
