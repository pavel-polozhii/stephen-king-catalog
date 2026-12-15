"""Turns the collected answers and the approved reference tables into the six sheet tables (docs/prepare.md).

Python only reads files (JSON, CSV, wikitext) and loads them as DuckDB tables; joining, grouping and
counting is in `sql/*.sql`, run in the order of `SQL_ORDER`. Every constant comes from `cfg`; the few
words below are the contract's own vocabulary and are passed to SQL as parameters.
SQL loading pattern copied from `nyc-rideshare-analysis` (`src/prepare.py`).
"""
import csv
import datetime as dt
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from src import common, parse_wikipedia, settings
from src.common import PrepareError, article_key, path_of

SQL_DIR = settings.REPO_ROOT / "sql"
SHEET_TABLES = ["books", "adaptations", "bestseller_weeks", "interest", "cleaning_log", "meta"]
WIKIDATA_QUERIES = ["books", "adaptations", "adaptation_sources", "adaptation_scores"]
# The order in which the SQL files run; each reads only tables made by files above it.
SQL_ORDER = ["init", "books_class", "release_labels", "releases_class", "post45_weeks", "wikipedia_match",
             "bestseller_weeks", "release_links", "release_scores", "adaptations", "books",
             "views_monthly", "seattle_class", "checkouts_monthly", "interest", "candidates",
             "problems", "cleaning_log", "meta"]
# The apostrophes of Post45 titles (contract wording, not a setting).
CURLY_APOSTROPHE, APOSTROPHE = "’", "'"
COUNT_COLUMN = re.compile(r"(_n|^year)$")


def run_sql(con, name):
    """Run sql/<name>.sql (every parameter is a table made by `load_*`)."""
    con.execute((SQL_DIR / f"{name}.sql").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- reading files

def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PrepareError(f"{path}: cannot read: {e}") from e


def read_csv(path, required):
    """The shared CSV reader, with every failure raised as PrepareError."""
    try:
        return common.read_csv(path, required, PrepareError)
    except OSError as e:
        raise PrepareError(f"{path}: cannot read: {e}") from e


def entity_id(uri):
    return uri.rsplit("/", 1)[-1] if uri else None


def _value(binding, key):
    cell = binding.get(key)
    return cell.get("value") if cell else None


def _frame(con, name, columns, rows):
    """Table `name` with the given {column: SQL type} filled from `rows` (tuples)."""
    con.execute(f"CREATE OR REPLACE TABLE {name} ({', '.join(f'{c} {t}' for c, t in columns.items())})")
    if rows:
        frame = pd.DataFrame(rows, columns=list(columns), dtype=object)
        con.register("_frame", frame)
        con.execute(f"INSERT INTO {name} SELECT * FROM _frame")
        con.unregister("_frame")


def _one_column(con, name, column, values, sql_type="VARCHAR"):
    _frame(con, name, {column: sql_type}, [(v,) for v in values])


def title_key(title):
    """The Seattle title key (docs/prepare.md, `title_key`)."""
    s = unicodedata.normalize("NFKD", title)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace(CURLY_APOSTROPHE, APOSTROPHE).replace("&", " and ")
    s = re.sub(r"\s*/\s.*", "", s, count=1, flags=re.S)
    s = re.sub(r"\s*/\s*$", "", s)
    s = re.sub(r"\[[^\]]*\]", "", s)
    s = re.sub(r"\([^)]*\)", "", s)
    s = s.split(":", 1)[0].replace(APOSTROPHE, "")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def load_settings(con, cfg, today):
    p = cfg["prepare"]
    last_complete = (today.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
    _frame(con, "params", {
        "max_missing_share": "DOUBLE", "post45_last_year": "INTEGER", "author_pattern": "VARCHAR",
        "window_months": "INTEGER", "last_complete_month": "VARCHAR", "current_year": "INTEGER",
        "co_authored_prefix": "VARCHAR", "no_book_title": "VARCHAR", "rt_reviewer": "VARCHAR",
        "rt_method": "VARCHAR", "mc_reviewer": "VARCHAR", "mc_method": "VARCHAR"},
        [(p["max_missing_share"], p["post45_last_year"], p["wikipedia_author_pattern"], p["window_months"],
          last_complete, today.year, p["coauthor_signature_prefix"], p["no_book_title"], p["rotten_tomatoes"]["reviewer"],
          p["rotten_tomatoes"]["method"], p["metacritic"]["reviewer"], p["metacritic"]["method"])])
    _one_column(con, "king_ids", "id", p["king_ids"])
    _one_column(con, "post45_authors", "author", p["post45_authors"])
    _one_column(con, "candidate_forms", "form", p["candidate_forms"])
    _one_column(con, "candidate_kinds_without_form", "kind", p["candidate_kinds_without_form"])
    _one_column(con, "edition_kinds", "kind", p["edition_kinds"])
    _one_column(con, "counted_relations", "relation", p["counted_relations"])
    _one_column(con, "closed_year_weeks", "weeks", p["closed_year_weeks"], "INTEGER")
    _one_column(con, "creator_prefixes", "prefix", [x.upper() for x in cfg["seattle"]["creator_prefixes"]])
    _frame(con, "material_kinds", {"material": "VARCHAR", "kind": "VARCHAR"},
           [(k.upper(), v) for k, v in p["seattle_material_kinds"].items()])


def load_reference(con, cfg):
    ref = path_of(cfg["prepare"]["reference_dir"])
    def table(name, path, columns, types=None, rename=None, unique=None):
        rows = read_csv(path, columns)
        types, rename = types or {}, rename or {}
        _frame(con, name, {rename.get(c, c): types.get(c, "VARCHAR") for c in columns},
               [tuple(_cast(r[c], types.get(c)) for c in columns) for r in rows])
        if unique:
            seen = [r[unique] for r in rows]
            dup = sorted({k for k in seen if seen.count(k) > 1})
            if dup:
                raise PrepareError(f"{path}: {unique} repeated: {dup[:5]}")
    table("ref_books", ref / "books.csv", ["wikidata_id", "title", "year", "kind", "status", "part_of",
                                           "signature", "enwiki", "card_note"], {"year": "INTEGER"}, unique="wikidata_id")
    table("ref_adaptations", ref / "adaptations.csv", ["wikidata_id", "title", "year", "kind", "status",
          "relation", "foreign_remake", "book_override"], {"year": "INTEGER"}, unique="wikidata_id")
    table("ref_release_kinds", ref / "release_kinds.csv", ["label", "kind", "priority"], {"priority": "INTEGER"}, unique="label")
    table("ref_post45_books", ref / "post45_books.csv", ["post45_title", "wikidata_id", "status"], unique="post45_title")
    table("ref_wikipedia_titles", ref / "wikipedia_titles.csv", ["link_or_title", "wikidata_id"])
    table("ref_articles", path_of(cfg["pageviews"]["articles"]), ["article", "from", "to", "wikidata_id", "kind"],
          rename={"from": "from_month", "to": "to_month"})
    table("ref_seattle_authors", path_of(cfg["seattle"]["authors"]), ["creator", "status"], unique="creator")
    table("ref_seattle_titles", ref / "seattle_titles.csv", ["title_key", "wikidata_id", "translation"], unique="title_key")


def _cast(value, sql_type):
    value = (value or "").strip() if sql_type else (value or "")
    if sql_type == "INTEGER":
        return int(value) if value else None
    return value


def load_wikidata(con, cfg):
    raw = path_of(cfg["wikidata"]["raw_dir"])
    answers = {}
    for name in WIKIDATA_QUERIES:
        answers[name] = _json(raw / f"{name}.json").get("results", {}).get("bindings")
        if answers[name] is None:
            raise PrepareError(f"{raw / (name + '.json')}: no results")
    v = _value
    _frame(con, "wd_books", {"ord": "INTEGER", "id": "VARCHAR", "label": "VARCHAR", "kinds": "VARCHAR",
                             "forms": "VARCHAR", "enwiki": "VARCHAR"},
           [(i, entity_id(v(b, "work")), v(b, "workLabel") or "", v(b, "kinds") or "", v(b, "forms") or "",
             v(b, "enwiki") or "") for i, b in enumerate(answers["books"])])
    _frame(con, "wd_adaptations", {"ord": "INTEGER", "id": "VARCHAR", "label": "VARCHAR", "kinds": "VARCHAR",
                                   "directors": "VARCHAR", "enwiki": "VARCHAR"},
           [(i, entity_id(v(b, "work")), v(b, "workLabel") or "", v(b, "kinds") or "", v(b, "directors") or "",
             v(b, "enwiki") or "") for i, b in enumerate(answers["adaptations"])])
    _frame(con, "wd_sources", {"work": "VARCHAR", "src": "VARCHAR", "src_label": "VARCHAR",
                               "src_author": "VARCHAR", "parent": "VARCHAR", "parent_year": "INTEGER"},
           [(entity_id(v(b, "work")), entity_id(v(b, "src")), v(b, "srcLabel") or "",
             entity_id(v(b, "srcAuthor")), entity_id(v(b, "parent")),
             int(v(b, "parentDate")[:4]) if v(b, "parentDate") else None) for b in answers["adaptation_sources"]])
    _frame(con, "wd_scores", {"ord": "INTEGER", "work": "VARCHAR", "score": "VARCHAR", "by_id": "VARCHAR",
                              "method": "VARCHAR", "when_at": "VARCHAR"},
           [(i, entity_id(v(b, "work")), v(b, "score") or "", entity_id(v(b, "by")),
             entity_id(v(b, "method")), v(b, "when") or None) for i, b in enumerate(answers["adaptation_scores"])])
    fetched = []
    for name in WIKIDATA_QUERIES:
        stamp = _json(raw / f"{name}.meta.json").get("fetched_at")
        if not stamp:
            raise PrepareError(f"{raw / (name + '.meta.json')}: no fetched_at")
        fetched.append((name, _utc(stamp)))
    _frame(con, "wikidata_meta", {"name": "VARCHAR", "fetched_at": "VARCHAR"}, fetched)


def _utc(stamp):
    when = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_post45(con, cfg):
    path = path_of(cfg["post45"]["dest"])
    columns = ["year", "week", "rank", "title_id", "title", "author"]
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
            if [c for c in columns if c not in (reader.fieldnames or [])]:
                raise PrepareError(f"{path}: header is not {' '.join(columns)}")
            rows = list(reader)
    except OSError as e:
        raise PrepareError(f"{path}: cannot read: {e}") from e
    _frame(con, "post45_rows", {"week": "VARCHAR", "rank_n": "INTEGER", "title": "VARCHAR",
                                "lookup_title": "VARCHAR", "author": "VARCHAR"},
           [(r["week"], int(r["rank"]), r["title"], r["title"].replace(CURLY_APOSTROPHE, APOSTROPHE),
             r["author"]) for r in rows])


def load_wikipedia(con, cfg):
    """Week rows of every year page (a year in both folders: the frozen one); returns the layout problems."""
    frozen, raw = path_of(cfg["wikipedia"]["frozen_dir"]), path_of(cfg["wikipedia"]["raw_dir"])
    pages = {}
    for folder, is_frozen in ((raw, False), (frozen, True)):         # frozen last: it wins
        for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            if p.stem.isdigit():
                pages[int(p.stem)] = (p, is_frozen)
    rows, page_rows, problems = [], [], []
    for year, (path, is_frozen) in sorted(pages.items()):
        doc = _json(path)
        doc.setdefault("year", year)
        page_rows.append((doc["year"], is_frozen, doc.get("timestamp") or ""))
        try:
            found = parse_wikipedia.weeks(doc, cfg)
        except parse_wikipedia.LayoutError as e:
            problems.append(f"wikipedia {e}")
            continue
        rows += [(doc["year"], i, w.week, parse_wikipedia.plain(w.title), w.link, w.author, w.link_week)
                 for i, w in enumerate(found)]
    _frame(con, "wikipedia_pages", {"year": "INTEGER", "frozen": "BOOLEAN", "revision": "VARCHAR"}, page_rows)
    _frame(con, "wikipedia_rows", {"year": "INTEGER", "ord": "INTEGER", "week": "VARCHAR",
                                   "title_text": "VARCHAR", "link": "VARCHAR", "author": "VARCHAR",
                                   "link_week": "VARCHAR"}, rows)
    return problems


def load_pageviews(con, cfg):
    raw = path_of(cfg["pageviews"]["raw_dir"])
    rows = []
    for i, a in enumerate(read_csv(path_of(cfg["pageviews"]["articles"]), ["article", "from", "to",
                                                                           "wikidata_id", "kind"])):
        doc = _json(raw / f"{article_key(a['article'])}.json")
        rows += [(i, a["wikidata_id"], a["kind"], a["from"].strip() or None, a["to"].strip() or None,
                  month, int(views)) for month, views in doc.get("items") or []]
    _frame(con, "pageview_rows", {"article_ord": "INTEGER", "item_id": "VARCHAR", "article_kind": "VARCHAR",
                                  "from_month": "VARCHAR", "to_month": "VARCHAR", "month": "VARCHAR",
                                  "views": "BIGINT"}, rows)


def load_seattle(con, cfg):
    raw = path_of(cfg["seattle"]["raw_dir"])
    data = _json(raw / "checkouts.json")
    stamp = data.get("rows_updated_at")
    if stamp is None:
        raise PrepareError(f"{raw / 'checkouts.json'}: no rows_updated_at")
    rows = [(i, r["title"], title_key(r["title"]), r["creator"], r["materialtype"],
             f"{int(r['checkoutyear']):04d}-{int(r['checkoutmonth']):02d}", int(r["checkouts"]))
            for i, r in enumerate(data.get("rows") or [])]
    _frame(con, "seattle_rows", {"ord": "INTEGER", "title": "VARCHAR", "title_key": "VARCHAR",
                                 "creator": "VARCHAR", "material": "VARCHAR", "month": "VARCHAR",
                                 "checkouts": "BIGINT"}, rows)
    updated = dt.datetime.fromtimestamp(int(stamp), dt.timezone.utc)
    _frame(con, "seattle_meta", {"updated_at": "VARCHAR"}, [(updated.strftime("%Y-%m-%d"),)])


# ---------------------------------------------------------------- running

@dataclass
class Result:
    tables: dict
    problems: list
    candidates: list


def _rows(con, query):
    cur = con.execute(query)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def _sheet(con, name):
    """Rows of sheet table `name` as dicts: text columns never None, count columns None when empty."""
    out = []
    for row in _rows(con, f"SELECT * FROM sheet_{name}"):
        out.append({k: (v if COUNT_COLUMN.search(k) else ("" if v is None else v)) for k, v in row.items()})
    return out


def run(cfg, today, run_id, now) -> Result:
    """Everything of docs/prepare.md; `now` is an aware datetime for meta.written_at."""
    con = duckdb.connect()
    try:
        load_settings(con, cfg, today)
        load_reference(con, cfg)
        load_wikidata(con, cfg)
        load_post45(con, cfg)
        problems = load_wikipedia(con, cfg)
        load_pageviews(con, cfg)
        load_seattle(con, cfg)
        _frame(con, "run_info", {"run_id": "VARCHAR", "written_at": "VARCHAR"},
               [(run_id, now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))])
        for name in SQL_ORDER:
            run_sql(con, name)
        tables = {name: _sheet(con, name) for name in SHEET_TABLES}
        problems += [r["text"] for r in _rows(con, "SELECT text FROM problems ORDER BY text")]
        candidates = _rows(con, 'SELECT kind, "key", detail FROM candidates ORDER BY kind, "key", detail')
    finally:
        con.close()
    return Result(tables, problems, candidates)


def write_tables(tables, out_dir):
    """One CSV per table, `<name>.csv`: header row, `\\n` line ends, empty for None."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with open(out_dir / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(list(rows[0]) if rows else [])
            for row in rows:
                writer.writerow(["" if v is None else v for v in row.values()])


def main(argv=None) -> int:
    cfg = settings.load()
    now = dt.datetime.now(dt.timezone.utc)
    try:
        result = run(cfg, now.date(), now.strftime("%Y%m%dT%H%M%SZ"), now)
    except PrepareError as e:
        print(f"prepare: {e}", file=sys.stderr)
        return 1
    for problem in result.problems:
        print(f"PROBLEM {problem}")
    for c in result.candidates:
        print(f"candidate {c['kind']} {c['key']} {c['detail']}")
    if result.problems:
        return 1
    write_tables(result.tables, path_of(cfg["prepare"]["sheets_dir"]))
    print("prepared " + ", ".join(f"{k}:{len(v)}" for k, v in result.tables.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
