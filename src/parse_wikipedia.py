"""Reads one year's "number-one books" page into week rows (docs/prepare.md, "Reading a page").

Only the Fiction table is read. Cells are split by hand because the pages mix layouts (plain cells,
`!scope=row|{{dts|…}}`, `rowspan` that differs per column); a layout that is not recognised raises
`LayoutError` instead of guessing, so a changed page turns the weekly run red.
"""
import calendar
import datetime as dt
import re
from dataclasses import dataclass

from src.common import PrepareError

ATTRIBUTES = ("rowspan=", "colspan=", "scope=", "align=", "style=", "class=")
ROWSPAN = re.compile(r"rowspan\s*=\s*[\"']?\s*(\d+)")
LINK = re.compile(r"\[\[\s*([^\[\]|#]*?)\s*(?:[|#][^\[\]]*)?\]\]")
MARKUP_LINK = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]]*)\]\]")
TITLE_COLUMN, AUTHOR_COLUMN = 1, 2          # by position: 0 date, 1 title, 2 author, last reference


class LayoutError(PrepareError):
    """The page does not look like the layouts this reader knows."""


@dataclass
class Week:
    week: str
    title: str
    link: str | None
    author: str
    link_week: str | None = None     # the date of the reference link, a cross-check of `week`


def _top_level(text, pattern, first_only=False):
    """Positions (start, end) of `pattern` matches that are outside `[[…]]` and `{{…}}`."""
    found, depth, i = [], 0, 0
    while i < len(text):
        two = text[i:i + 2]
        if two in ("[[", "{{"):
            depth += 1
            i += 2
            continue
        if two in ("]]", "}}"):
            depth = max(depth - 1, 0)
            i += 2
            continue
        m = pattern.match(text, i) if depth == 0 else None
        if m and m.end() > i:
            found.append((i, m.end()))
            if first_only:
                break
            i = m.end()
            continue
        i += 1
    return found


def _split(text, pattern):
    parts, start = [], 0
    for a, b in _top_level(text, pattern):
        parts.append(text[start:a])
        start = b
    parts.append(text[start:])
    return parts


_SEPARATOR = re.compile(r"\|\||!!")
_BAR = re.compile(r"\|")


def _cell(raw):
    """(attribute text, cell text) of one cell; `attrs | text` only when the part before the first
    outer bar names an attribute."""
    bars = _top_level(raw, _BAR, first_only=True)
    if bars:
        before = raw[:bars[0][0]]
        if any(a in before for a in ATTRIBUTES):
            return before, raw[bars[0][1]:].strip()
    return "", raw.strip()


def _cells(lines):
    cells = []
    for line in lines:
        if line[:1] in ("|", "!") and not line.startswith("|+"):
            for raw in _split(line[1:], _SEPARATOR):
                cells.append(_cell(raw))
    return cells


def _table(wikitext, cfg):
    section = cfg["prepare"]["wikipedia_section"]
    at = wikitext.find(section)
    if at < 0:
        raise LayoutError(f"no section {section}")
    start = wikitext.find("{|", at)
    if start < 0:
        raise LayoutError(f"no table after {section}")
    end = wikitext.find("\n|}", start)
    if end < 0:
        raise LayoutError("table is not closed")
    return wikitext[start:end]


def weeks(doc, cfg) -> list[Week]:
    """Every row of the Fiction table of one saved page, in page order."""
    year = doc.get("year")
    try:
        return _weeks(doc, cfg)
    except LayoutError as e:
        raise LayoutError(f"{year}: {e}") from None


def _weeks(doc, cfg):
    week_link = re.compile(cfg["prepare"]["wikipedia_week_link"])
    parts = re.split(r"(?m)^\|-.*$", _table(doc.get("wikitext") or "", cfg))
    columns = len(_cells(parts[0].split("\n")))
    if columns < 3:
        raise LayoutError(f"header has {columns} columns")
    carried = [None] * columns          # per column: [rows left, cell text]
    result = []
    for number, part in enumerate(parts[1:], 1):
        own = _cells(part.split("\n"))
        if not own:
            continue
        row, used, texts = [], 0, []
        for col in range(columns):
            if carried[col] and carried[col][0] > 0:
                carried[col][0] -= 1
                row.append(carried[col][1])
                continue
            if used == len(own):
                raise LayoutError(f"row {number} has too few cells")
            attrs, text = own[used]
            used += 1
            span = ROWSPAN.search(attrs)
            if span and int(span.group(1)) > 1:
                carried[col] = [int(span.group(1)) - 1, text]
            row.append(text)
        if used != len(own):
            raise LayoutError(f"row {number} has too many cells")
        hit = next((m for _, text in own if (m := week_link.search(text))), None)
        link_week = "-".join(hit.groups()) if hit else None
        week = _cell_date(row[0], doc.get("year")) or link_week
        if not week:
            raise LayoutError(f"row {number} has no readable date")
        link = LINK.search(row[TITLE_COLUMN])
        result.append(Week(week=week, link_week=link_week, title=row[TITLE_COLUMN],
                           link=link.group(1) if link else None, author=row[AUTHOR_COLUMN]))
    return result


MONTHS = {calendar.month_name[i].lower(): i for i in range(1, 13)}
DATE_CELL = re.compile(r"([A-Za-z]+)\s+(\d{1,2})\b")


def _cell_date(text, year):
    """`YYYY-MM-DD` from a date cell such as `January 3` or `{{dts|January 2}}`; None when unreadable."""
    for name, day in DATE_CELL.findall(text):
        month = MONTHS.get(name.lower())
        if month:
            try:
                return dt.date(int(year), month, int(day)).isoformat()
            except (ValueError, TypeError):
                return None
    return None


def plain(text):
    """A title cell without wiki markup and italics: `''[[A|B]]''` → `B`."""
    return MARKUP_LINK.sub(r"\1", text).replace("''", "").strip()
