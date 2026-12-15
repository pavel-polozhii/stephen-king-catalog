"""Wikipedia monthly page views of every article of the articles list."""
import datetime as dt
import time
from urllib.parse import quote

from src import fetch
from src.common import article_key, now_iso, path_of, read_articles, write_json


def run(cfg, today=None, sleep=time.sleep) -> dict:
    today = today or dt.date.today()
    pv = cfg["pageviews"]
    articles = read_articles(cfg)
    start = dt.date.fromisoformat(str(pv["first_day"])).strftime("%Y%m%d00")
    end = today.strftime("%Y%m%d00")
    out = path_of(pv["raw_dir"])
    not_found = 0
    for number, article in enumerate(articles):
        if number:
            sleep(pv["pause_s"])
        url = pv["url"].format(article=quote(article.replace(" ", "_"), safe=""), start=start, end=end)
        answer = fetch.get_json(url, cfg, allow_404=True, sleep=sleep)
        if answer is None:
            items = []
            not_found += 1
        else:
            if not isinstance(answer.get("items"), list):
                raise fetch.FetchError(f"{url}: answer has no items")
            items = [[f"{i['timestamp'][:4]}-{i['timestamp'][4:6]}", i["views"]] for i in answer["items"]]
        write_json(out / f"{article_key(article)}.json",
                   {"article": article, "fetched_at": now_iso(), "not_found": answer is None, "items": items})
    return {"articles": len(articles), "not_found": not_found}
