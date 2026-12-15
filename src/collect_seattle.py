"""Seattle Public Library checkouts of King and Bachman books, summed by title, format and month."""
import time

from src import fetch
from src.common import now_iso, path_of, read_csv, write_json


def _quoted(value):
    return "'" + value.replace("'", "''") + "'"


def run(cfg, today=None, sleep=time.sleep) -> dict:
    s = cfg["seattle"]
    out = path_of(s["raw_dir"])
    coauthors = [r["creator"] for r in read_csv(path_of(s["authors"]), ["creator", "status"])
                 if r["status"] == "coauthor"]
    where = " or ".join([f"upper(creator) like {_quoted(prefix + '%')}" for prefix in s["creator_prefixes"]]
                        + [f"creator = {_quoted(name)}" for name in coauthors])
    columns = ",".join(s["group_by"])
    size = s["page_size"]

    meta = fetch.get_json(s["meta"], cfg, sleep=sleep)
    write_json(out / "meta.json", meta)
    try:
        updated = meta["rowsUpdatedAt"]
    except (KeyError, TypeError):
        raise fetch.FetchError(f"{s['meta']}: no rowsUpdatedAt") from None

    rows, pages = [], 0
    while True:
        sleep(s["pause_s"])
        page = fetch.get_json(s["resource"], cfg, sleep=sleep, params={
            "$select": columns + ",sum(checkouts) as checkouts", "$where": where, "$group": columns,
            "$order": columns, "$limit": size, "$offset": pages * size})
        if not isinstance(page, list):
            raise fetch.FetchError(f"{s['resource']}: answer is not a list of rows")
        pages += 1
        rows.extend(page)
        if len(page) < size:
            break
    if not rows:
        raise fetch.FetchError(f"{s['resource']}: zero rows")
    write_json(out / "checkouts.json", {"fetched_at": now_iso(), "rows_updated_at": updated, "rows": rows})
    return {"rows": len(rows), "pages": pages, "rows_updated_at": updated}
