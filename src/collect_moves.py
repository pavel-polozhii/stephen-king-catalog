"""Old names of articles, read from "moved page" lines in each article's own history."""
import re
import time

from src import fetch
from src.common import article_key, now_iso, path_of, read_articles, write_json


def run(cfg, today=None, sleep=time.sleep) -> dict:
    mv = cfg["moves"]
    pattern = re.compile(mv["comment_pattern"])
    articles = read_articles(cfg, current_only=True)
    out = path_of(mv["raw_dir"])
    asked, total = False, 0
    for article in articles:
        moves, extra = [], {}
        while True:
            if asked:
                sleep(mv["pause_s"])
            asked = True
            params = {"action": "query", "prop": "revisions", "rvprop": "timestamp|comment",
                      "rvlimit": "max", "titles": article, "format": "json", "formatversion": 2, **extra}
            answer = fetch.get_json(cfg["wikipedia"]["api"], cfg, params=params, sleep=sleep)
            try:
                page = answer["query"]["pages"][0]
            except (KeyError, IndexError, TypeError):
                raise fetch.FetchError(f"moves {article}: unexpected answer") from None
            if page.get("missing"):
                raise fetch.FetchError(f"moves {article}: the page is missing")
            for revision in page.get("revisions", []):
                found = pattern.search(revision.get("comment") or "")
                if found:
                    moves.append({"timestamp": revision["timestamp"],
                                  "old": found.group("old"), "new": found.group("new")})
            if "continue" not in answer:
                break
            extra = dict(answer["continue"])
        write_json(out / f"{article_key(article)}.json",
                   {"article": article, "fetched_at": now_iso(), "moves": moves})
        total += len(moves)
    return {"articles": len(articles), "moves": total}
