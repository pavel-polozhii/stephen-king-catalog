"""Wikidata: runs every query of `wikidata.queries_dir` and saves each answer as it came."""
import time

from src import fetch
from src.common import now_iso, path_of, write_json


def run(cfg, today=None, sleep=time.sleep) -> dict:
    wd = cfg["wikidata"]
    out = path_of(wd["raw_dir"])
    queries = {}
    for number, file in enumerate(sorted(path_of(wd["queries_dir"]).glob("*.rq"))):
        if number:
            sleep(wd["pause_s"])
        name = file.stem
        answer = fetch.get_json(wd["endpoint"], cfg, sleep=sleep,
                                params={"query": file.read_text(encoding="utf-8"), "format": "json"},
                                headers={"Accept": "application/sparql-results+json"})
        try:
            rows = len(answer["results"]["bindings"])
        except (KeyError, TypeError):
            raise fetch.FetchError(f"wikidata query {name}: answer has no results.bindings") from None
        if rows == 0:
            raise fetch.FetchError(f"wikidata query {name}: zero rows (an empty answer is a red run)")
        write_json(out / f"{name}.json", answer)
        write_json(out / f"{name}.meta.json", {"query": name, "fetched_at": now_iso(), "rows": rows})
        queries[name] = rows
    return {"queries": queries}
