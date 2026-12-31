"""Award history scraped from thepwhl.com/en/awards.

The HockeyTech feed has a ``playerAwards`` field but the PWHL leaves it switched off.
The league's awards page is server-rendered with its CMS content embedded as JSON:
each award is a rich-text block with a heading and a table of
``Season | Winner | Finalists`` (or ``Points Leader(s)``, ``First Team`` ...) rows.
"""

import json
import re
from collections.abc import Iterator
from typing import Any

from .models import AwardEntry

AWARDS_URL = "https://www.thepwhl.com/en/awards"

_PAGE_JSON_RE = re.compile(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', re.DOTALL)
_NAME_TEAM_RE = re.compile(r"^(?P<name>.+?)\s*\((?P<team>[A-Z]{2,4})\)$")
_KEEP_UPPER = {"MVP", "PWHL", "OT", "PP"}
_SMALL_WORDS = {"of", "the", "for", "and", "a", "an", "in", "on"}


def _text(node: Any) -> str:
    if isinstance(node, dict):
        return (node.get("text") or "") + "".join(_text(c) for c in node.get("children") or [])
    if isinstance(node, list):
        return "".join(_text(c) for c in node)
    return ""


def _find(node: Any, types: set[str]) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if node.get("type") in types:
            yield node
        for child in node.get("children") or []:
            yield from _find(child, types)
    elif isinstance(node, list):
        for child in node:
            yield from _find(child, types)


def _title(text: str) -> str:
    words = []
    for index, word in enumerate(text.split()):
        core = word.strip('"“”')
        if core.upper() in _KEEP_UPPER:
            words.append(word.upper())
        elif index > 0 and core.lower() in _SMALL_WORDS:
            words.append(word.lower())
        else:
            words.append(word.lower().title() if core.isupper() else word)
    return " ".join(words)


def _cell_people(cell: str) -> Iterator[tuple[str, str | None]]:
    """Yield (name, team_code) from a cell like "A (BOS)\\nB (MTL)" or "A (BOS)\\/B (NY)"."""
    for raw_line in re.split(r"\n|\\/|/", cell):
        line = raw_line.strip()
        if not line or line.endswith(":"):  # "Forwards:", "Defenders:" sub-headings
            continue
        match = _NAME_TEAM_RE.match(line)
        if match:
            yield match.group("name").strip(), match.group("team")
        elif ":" in line:  # "Ashton Bell: Heros Hockey" (winner: charity)
            yield line.split(":", 1)[0].strip(), None
        elif len(line.split()) >= 2:
            yield line, None


def _column_award(heading: str, header: str) -> tuple[str, str] | None:
    """Map a table column to (award name, result)."""
    h = header.strip().lower()
    if h in ("winner", "winners"):
        return _title(heading), "winner"
    if h == "finalists":
        return _title(heading), "finalist"
    if h == "season" or not h:
        return None
    name = re.sub(r"\(s\)", "", header).strip()
    if "ALL-STAR" in heading.upper() and not name.lower().startswith("all-"):
        name = f"All-Star {name}"
    return _title(name), "winner"


def parse_awards_page(html: str) -> list[AwardEntry]:
    match = _PAGE_JSON_RE.search(html)
    if not match:
        return []
    page = json.loads(match.group(1))
    content = (page.get("props") or {}).get("pageData", {}).get("content") or []

    entries: list[AwardEntry] = []
    for block in content:
        rich = block.get("json_rich_text") if isinstance(block, dict) else None
        if not rich:
            continue
        heading = next((_text(h).strip() for h in _find(rich, {"h1", "h2", "h3", "h4", "h5"})), "")
        rows = [[_text(c) for c in tr.get("children") or []] for tr in _find(rich, {"tr"})]
        if not heading or len(rows) < 2:
            continue
        header, *body = rows
        columns = [_column_award(heading, h) for h in header]
        for row in body:
            season = row[0].strip() if row else ""
            if not season:
                continue
            for column, cell in zip(columns[1:], row[1:], strict=False):
                if column is None:
                    continue
                award, result = column
                for name, team in _cell_people(cell):
                    entries.append(
                        AwardEntry(
                            award=award,
                            season_label=season,
                            result=result,
                            name=name,
                            team_code=team,
                        )
                    )
    return entries
