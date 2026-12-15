"""Logic shared by the collectors: config paths, atomic writes, the article key, the articles CSV."""
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path

from src import settings
from src.fetch import FetchError


def path_of(value) -> Path:
    """A path from the config: relative to the repo root unless absolute."""
    return settings.REPO_ROOT / value      # an absolute right-hand side wins


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def write_bytes(path, data: bytes):
    """Write to `<name>.part` and rename when complete: a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    try:
        part.write_bytes(data)
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def write_json(path, obj):
    write_bytes(path, json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8"))


def article_key(article: str) -> str:
    """File name stem of an article's raw file: 16 hex characters of the SHA-1 of the title."""
    return hashlib.sha1(article.encode("utf-8")).hexdigest()[:16]


def read_csv(path, required, error=FetchError):
    """Rows of a CSV with a header; `error` (default FetchError) when a required column is missing."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise error(f"{path}: no column {', '.join(missing)}")
        return list(reader)


def read_articles(cfg, current_only=False):
    """Distinct values of column `article` of the articles CSV, in file order.

    `current_only`: only rows whose column `to` is empty (the current names)."""
    path = path_of(cfg["pageviews"]["articles"])
    rows = read_csv(path, ["article", "to"] if current_only else ["article"])
    seen = []
    for row in rows:
        article = row["article"]
        if not article or article in seen:
            continue
        if current_only and (row["to"] or "").strip():
            continue
        seen.append(article)
    if not seen:
        raise FetchError(f"{path}: no articles")
    return seen


class PrepareError(Exception):
    """Input that cannot be read at all (missing file, broken JSON, missing column of a reference table)."""
