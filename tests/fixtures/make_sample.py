"""Builds the small sample in tests/fixtures/sample/ from the full collected answers.

Run from the repo root after a full collection: `.venv/bin/python -m tests.fixtures.make_sample`.
Real rows are copied as they are; invented rows (for cases absent from the real data) carry an id
starting with Q9000000 and the word "INVENTED" in their label, title or creator.
The title key here is the test side's own copy of the rule in docs/prepare.md, not the project code.
"""
import csv
import hashlib
import json
import re
import shutil
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "tests/fixtures/sample"
REF = ROOT / "tests/reference"

BOOKS = ["Q149552", "Q250123", "Q253925", "Q471024", "Q874295", "Q602288", "Q742226", "Q835739", "Q469889",
         "Q29344617", "Q30598023", "Q756675", "Q684614", "Q1189602", "Q1073160", "Q623394", "Q753290",
         "Q105473555", "Q112072533", "Q120998494", "Q124333108", "Q131405294", "Q1472204", "Q897784"]
OTHER_BOOK_ROWS = ["Q280898", "Q3219370", "local:dark-tower-1-5",               # cycle, omnibus
                   "Q19708189", "Q11868310"]                                    # excluded
EDITIONS = ["Q58848026", "Q122121855"]                                          # editions of Carrie
DROPPED_FROM_ANSWER = {"Q250123"}         # Christine: a known book Wikidata "lost" (known_missing)
RELEASES = ["Q162672", "Q532461", "Q1045023", "Q45384", "Q133852728", "Q172241", "Q494722", "Q695209",
            "Q29479900", "Q1131225", "Q17137755", "Q25136484", "Q42726338", "Q112845107", "Q908213",
            "Q55102449", "Q120733524", "Q21647114", "Q744102", "Q387603", "Q909149", "Q727223",
            "Q108552200", "Q753449", "Q1637939", "Q829996", "Q17050502", "Q4179476", "Q56328014",
            "Q130220950"]
DROPPED_RELEASES = {"Q1637939"}           # Thinner (1996): a known release absent from the answer
SEATTLE_KEYS = {"holly", "fairy tale", "gwendys button box", "the shawshank redemption", "thinner",
                "cuento de hadas", "chasing the boogeyman", "on writing", "the stand", "christine"}
SEATTLE_EXTRA_CREATORS = {"King, Stephen Michael"}
POST45_OTHERS = ["Barbara Kingsolver", "Laurie R. King"]


def lit(v):
    return {"type": "literal", "value": v}


def uri(q):
    return {"type": "uri", "value": f"http://www.wikidata.org/entity/{q}"}


INVENTED_BOOK = {"work": uri("Q900000001"), "workLabel": lit("INVENTED Novel of 2027"),
                 "kinds": lit("literary work"), "forms": lit("novel"),
                 "firstDate": lit("2027-01-01T00:00:00Z"), "authors": lit("Stephen King"),
                 "enwiki": lit("INVENTED Novel (novel)")}
INVENTED_RELEASE = {"work": uri("Q900000002"), "workLabel": lit("INVENTED Film"), "kinds": lit("film"),
                    "published": lit("2026-12-01T00:00:00Z")}
INVENTED_KIND = {"work": uri("Q900000003"), "workLabel": lit("INVENTED Hologram Show"),
                 "kinds": lit("INVENTED hologram show"), "published": lit("2026-12-01T00:00:00Z")}
INVENTED_SEATTLE = [
    {"title": "INVENTED Holly Gibney novel spelling", "creator": "Stephen King", "materialtype": "EBOOK",
     "usageclass": "Digital", "checkouttype": "OverDrive", "checkoutyear": "2026", "checkoutmonth": "8",
     "checkouts": "7"},
    {"title": "Holly", "creator": "King, Stephen, 1947-2099 INVENTED", "materialtype": "BOOK",
     "usageclass": "Physical", "checkouttype": "Horizon", "checkoutyear": "2026", "checkoutmonth": "8",
     "checkouts": "5"},
    {"title": "Holly (INVENTED co-author row on a King-only book)", "creator": "Chizmar, Richard, 1965-",
     "materialtype": "BOOK", "usageclass": "Physical", "checkouttype": "Horizon", "checkoutyear": "2026",
     "checkoutmonth": "8", "checkouts": "3"}]


def title_key(t):
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.lower().replace("’", "'").replace("&", " and ")
    t = re.sub(r"\s*/\s+.*$|\s*/$", "", t)
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)", "", t)
    t = t.split(":")[0].replace("'", "")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def qid(row, name):
    return row.get(name, {}).get("value", "").rsplit("/", 1)[-1]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    raw = ROOT / "raw"
    books_ref = read_csv(REF / "books.csv")
    keep_ids = set(BOOKS) | set(OTHER_BOOK_ROWS) | set(EDITIONS)
    keep_ids |= {r["wikidata_id"] for r in books_ref if r["status"] == "part" and r["part_of"] in BOOKS}
    write_csv(OUT / "reference/books.csv", [r for r in books_ref if r["wikidata_id"] in keep_ids],
              list(books_ref[0]))

    wd = {name: json.loads((raw / f"wikidata/{name}.json").read_text(encoding="utf-8"))
          for name in ("books", "adaptations", "adaptation_sources", "adaptation_scores")}
    b = wd["books"]["results"]
    b["bindings"] = [r for r in b["bindings"] if qid(r, "work") in keep_ids
                     and qid(r, "work") not in DROPPED_FROM_ANSWER] + [INVENTED_BOOK]
    rel = set(RELEASES)
    a = wd["adaptations"]["results"]
    a["bindings"] = [r for r in a["bindings"] if qid(r, "work") in rel
                     and qid(r, "work") not in DROPPED_RELEASES] + [INVENTED_RELEASE, INVENTED_KIND]
    for name in ("adaptation_sources", "adaptation_scores"):
        res = wd[name]["results"]
        # A release Wikidata "lost" is gone from every query (they share one base set), as in reality.
        res["bindings"] = [r for r in res["bindings"] if qid(r, "work") in rel
                           and qid(r, "work") not in DROPPED_RELEASES]
    for name, obj in wd.items():
        write_json(OUT / f"raw/wikidata/{name}.json", obj)
        meta = json.loads((raw / f"wikidata/{name}.meta.json").read_text(encoding="utf-8"))
        meta["rows"] = len(obj["results"]["bindings"])
        write_json(OUT / f"raw/wikidata/{name}.meta.json", meta)

    ads = read_csv(REF / "adaptations.csv")
    write_csv(OUT / "reference/adaptations.csv", [r for r in ads if r["wikidata_id"] in rel], list(ads[0]))
    for name in ("release_kinds.csv", "wikipedia_titles.csv", "seattle_authors.csv"):
        shutil.copy(REF / name, OUT / "reference" / name)

    # Post45: King rows of the sample books, plus a few rows of other authors with "King" in the name.
    p45map = [r for r in read_csv(REF / "post45_books.csv") if r["wikidata_id"] in keep_ids]
    write_csv(OUT / "reference/post45_books.csv", p45map, ["post45_title", "wikidata_id", "status", "reason"])
    titles = {r["post45_title"] for r in p45map}
    src = (ROOT / "data/frozen/post45/nyt_full.tsv").read_text(encoding="utf-8").splitlines()
    kept, others = [src[0]], {o: 0 for o in POST45_OTHERS}
    for line in src[1:]:
        title, author = line.split("\t")[4:6]
        if title.replace("’", "'") in titles and ("King" in author or "Bachman" in author):
            kept.append(line)
        elif author in others and others[author] < 3:
            kept.append(line)
            others[author] += 1
    (OUT / "frozen/post45").mkdir(parents=True)
    (OUT / "frozen/post45/nyt_full.tsv").write_text("\n".join(kept) + "\n", encoding="utf-8")

    # Wikipedia: every page as it is.
    for folder, target in (("data/frozen/wikipedia", "frozen/wikipedia"), ("raw/wikipedia", "raw/wikipedia")):
        (OUT / target).mkdir(parents=True, exist_ok=True)
        for f in sorted((ROOT / folder).glob("*.json")):
            shutil.copy(f, OUT / target / f.name)

    # Page views: every article row of the sample items.
    arts = [r for r in read_csv(REF / "articles.csv") if r["wikidata_id"] in keep_ids | rel]
    write_csv(OUT / "reference/articles.csv", arts, list(arts[0]))
    for r in arts:
        key = hashlib.sha1(r["article"].encode("utf-8")).hexdigest()[:16]
        dest = OUT / f"raw/pageviews/{key}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(raw / f"pageviews/{key}.json", dest)

    # Seattle: rows of a few title keys, the namesake, and two invented rows.
    titles_ref = read_csv(REF / "seattle_titles.csv")
    write_csv(OUT / "reference/seattle_titles.csv", [r for r in titles_ref if r["title_key"] in SEATTLE_KEYS],
              list(titles_ref[0]))
    spl = json.loads((raw / "seattle/checkouts.json").read_text(encoding="utf-8"))
    spl["rows"] = [r for r in spl["rows"] if title_key(r["title"]) in SEATTLE_KEYS
                   or r["creator"] in SEATTLE_EXTRA_CREATORS] + INVENTED_SEATTLE
    write_json(OUT / "raw/seattle/checkouts.json", spl)
    shutil.copy(raw / "seattle/meta.json", OUT / "raw/seattle/meta.json")
    print("sample written to", OUT)


if __name__ == "__main__":
    main()
