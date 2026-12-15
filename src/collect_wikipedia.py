"""Wikipedia "number-one books of <year>" pages: closed years are frozen in git, the last two are raw."""
import datetime as dt
import os
import time

from src import fetch
from src.common import now_iso, path_of, write_json


def freeze(year, cfg):
    """Move `<raw_dir>/<year>.json` to `<frozen_dir>/<year>.json`. Whether to freeze is the weekly run's call."""
    wp = cfg["wikipedia"]
    raw = path_of(wp["raw_dir"]) / f"{year}.json"
    frozen = path_of(wp["frozen_dir"]) / f"{year}.json"
    if frozen.exists():
        raise fetch.FetchError(f"{frozen} already exists")
    if not raw.exists():
        raise fetch.FetchError(f"{raw} is missing")
    frozen.parent.mkdir(parents=True, exist_ok=True)
    os.replace(raw, frozen)


def run(cfg, today=None, sleep=time.sleep) -> dict:
    today = today or dt.date.today()
    wp = cfg["wikipedia"]
    raw_dir, frozen_dir = path_of(wp["raw_dir"]), path_of(wp["frozen_dir"])
    years, asked = {}, False
    for year in range(wp["first_year"], today.year + 1):
        if (frozen_dir / f"{year}.json").exists():
            years[str(year)] = "frozen"
            continue
        if asked:
            sleep(wp["pause_s"])
        asked = True
        title = wp["page_title"].format(year=year)
        answer = fetch.get_json(wp["api"], cfg, sleep=sleep, params={
            "action": "query", "prop": "revisions", "rvprop": "ids|timestamp|content", "rvslots": "main",
            "titles": title, "format": "json", "formatversion": 2})
        try:
            page = answer["query"]["pages"][0]
        except (KeyError, IndexError, TypeError):
            raise fetch.FetchError(f"wikipedia {title}: unexpected answer") from None
        if page.get("missing"):
            if year < today.year:
                raise fetch.FetchError(f"wikipedia {title}: a closed year must exist")
            (raw_dir / f"{year}.json").unlink(missing_ok=True)
            years[str(year)] = "missing"
            continue
        revision = page["revisions"][0]
        doc = {"year": year, "title": title, "pageid": page["pageid"], "revid": revision["revid"],
               "timestamp": revision["timestamp"], "fetched_at": now_iso(),
               "wikitext": revision["slots"]["main"]["content"]}
        if year <= today.year - 2:
            write_json(frozen_dir / f"{year}.json", doc)
            (raw_dir / f"{year}.json").unlink(missing_ok=True)    # one copy only
            years[str(year)] = "frozen_now"
        else:
            write_json(raw_dir / f"{year}.json", doc)
            years[str(year)] = "fetched"
    return {"years": years}
