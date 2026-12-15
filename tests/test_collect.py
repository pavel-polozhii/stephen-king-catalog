"""Contract tests for the collectors (docs/collect.md, "Collectors" and "CLI").

Every URL points at the scripted local server of conftest.py; every path points into tmp_path.
Pauses differ from config/settings.yaml, so a test passes only if the code reads them from cfg.
Expected values are written out literally.
"""
import copy
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

import pytest

from src import (collect, collect_moves, collect_pageviews, collect_post45, collect_seattle,
                 collect_wikidata, collect_wikipedia, fetch, settings)
from tests.conftest import Reply

TODAY = dt.date(2026, 11, 11)
WD_PAUSE, WP_PAUSE, PV_PAUSE, MV_PAUSE, SPL_PAUSE = 7, 3, 2, 4, 6
PAGE_SIZE = 2
TITLE = "List of The New York Times number-one books of {year}"


def key(article):
    return hashlib.sha1(article.encode("utf-8")).hexdigest()[:16]


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


@pytest.fixture
def cfg(server, tmp_path):
    c = copy.deepcopy(settings.load())
    c["http"].update(retries=1, retry_pause_s=11, timeout_s=2)
    c["wikidata"].update(endpoint=server.url("/sparql"), queries_dir=str(tmp_path / "queries"),
                         raw_dir=str(tmp_path / "raw/wikidata"), pause_s=WD_PAUSE)
    c["wikipedia"].update(api=server.url("/w/api.php"), raw_dir=str(tmp_path / "raw/wikipedia"),
                          frozen_dir=str(tmp_path / "frozen/wikipedia"), pause_s=WP_PAUSE)
    c["pageviews"].update(url=server.url("/pv/{article}/monthly/{start}/{end}"),
                          articles=str(tmp_path / "ref/articles.csv"),
                          raw_dir=str(tmp_path / "raw/pageviews"), pause_s=PV_PAUSE)
    c["moves"].update(raw_dir=str(tmp_path / "raw/moves"), pause_s=MV_PAUSE)
    c["seattle"].update(resource=server.url("/resource/x.json"), meta=server.url("/api/views/x.json"),
                        authors=str(tmp_path / "ref/seattle_authors.csv"), raw_dir=str(tmp_path / "raw/seattle"),
                        page_size=PAGE_SIZE, pause_s=SPL_PAUSE)
    c["post45"].update(url=server.url("/post45/nyt_full.tsv"), dest=str(tmp_path / "frozen/post45/nyt_full.tsv"))
    return c


def no_part_files(root):
    return [p for p in Path(root).rglob("*.part")] == []


# ---------------------------------------------------------------- Wikidata

def sparql_answer(rows):
    return {"head": {"vars": ["work"]}, "results": {"bindings": rows}}


def test_wikidata_runs_every_query_in_name_order(server, cfg, sleeper, tmp_path):
    q = tmp_path / "queries"
    q.mkdir()
    (q / "b_second.rq").write_text("SELECT ?b WHERE {}", encoding="utf-8")
    (q / "a_first.rq").write_text("SELECT ?a WHERE {}", encoding="utf-8")
    (q / "notes.txt").write_text("not a query", encoding="utf-8")
    answers = {"SELECT ?a WHERE {}": sparql_answer([{"work": {"value": "Q1"}}]),
               "SELECT ?b WHERE {}": sparql_answer([{"work": {"value": "Q2"}}, {"work": {"value": "Q3"}}])}
    server.add("/sparql", lambda r: Reply.json(answers[r.query["query"]]))
    summary = collect_wikidata.run(cfg, today=TODAY, sleep=sleeper)
    assert summary == {"queries": {"a_first": 1, "b_second": 2}}
    reqs = server.requests_for("/sparql")
    assert [r.query["query"] for r in reqs] == ["SELECT ?a WHERE {}", "SELECT ?b WHERE {}"]
    assert all(r.query["format"] == "json" for r in reqs)
    assert all(r.headers["accept"] == "application/sparql-results+json" for r in reqs)
    assert sleeper.calls == [WD_PAUSE]
    raw = tmp_path / "raw/wikidata"
    assert json.loads((raw / "b_second.json").read_text()) == answers["SELECT ?b WHERE {}"]
    meta = json.loads((raw / "a_first.meta.json").read_text())
    assert meta["query"] == "a_first" and meta["rows"] == 1 and meta["fetched_at"]
    assert no_part_files(tmp_path)


def test_wikidata_empty_answer_is_error_and_keeps_old_file(server, cfg, sleeper, tmp_path):
    q = tmp_path / "queries"
    q.mkdir()
    (q / "books.rq").write_text("SELECT ?x WHERE {}", encoding="utf-8")
    raw = tmp_path / "raw/wikidata"
    raw.mkdir(parents=True)
    (raw / "books.json").write_text('{"old": true}', encoding="utf-8")
    server.add_json("/sparql", sparql_answer([]))
    with pytest.raises(fetch.FetchError):
        collect_wikidata.run(cfg, today=TODAY, sleep=sleeper)
    assert (raw / "books.json").read_text() == '{"old": true}'


def test_wikidata_answer_without_bindings_is_error(server, cfg, sleeper, tmp_path):
    q = tmp_path / "queries"
    q.mkdir()
    (q / "books.rq").write_text("SELECT ?x WHERE {}", encoding="utf-8")
    server.add_json("/sparql", {"head": {}})
    with pytest.raises(fetch.FetchError):
        collect_wikidata.run(cfg, today=TODAY, sleep=sleeper)


def test_real_queries_folder_has_the_four_queries():
    folder = settings.REPO_ROOT / settings.load()["wikidata"]["queries_dir"]
    assert sorted(p.stem for p in folder.glob("*.rq")) == [
        "adaptation_scores", "adaptation_sources", "adaptations", "books"]


# ---------------------------------------------------------------- Post45

BODY = b"year\tweek\trank\ttitle_id\ttitle\tauthor\n1977\t1977-03-27\t8\t1\tTHE SHINING\tStephen King\n"


def test_post45_downloads_once_and_checks_sum(server, cfg, sleeper, tmp_path):
    cfg["post45"]["sha256"] = hashlib.sha256(BODY).hexdigest()
    server.add_static("/post45/nyt_full.tsv", BODY)
    assert collect_post45.run(cfg, today=TODAY, sleep=sleeper) == {"post45": "downloaded"}
    dest = Path(cfg["post45"]["dest"])
    assert dest.read_bytes() == BODY
    meta = json.loads(Path(str(dest) + ".meta.json").read_text())
    assert meta["sha256"] == hashlib.sha256(BODY).hexdigest() and meta["size"] == len(BODY)
    assert meta["url"] == cfg["post45"]["url"] and meta["fetched_at"]
    assert collect_post45.run(cfg, today=TODAY, sleep=sleeper) == {"post45": "present"}
    assert len(server.requests) == 1


def test_post45_wrong_sum_writes_nothing(server, cfg, sleeper, tmp_path):
    cfg["post45"]["sha256"] = "0" * 64
    server.add_static("/post45/nyt_full.tsv", BODY)
    with pytest.raises(fetch.FetchError):
        collect_post45.run(cfg, today=TODAY, sleep=sleeper)
    assert not Path(cfg["post45"]["dest"]).exists()
    assert no_part_files(tmp_path)


def test_post45_changed_frozen_file_is_error_without_request(server, cfg, sleeper):
    cfg["post45"]["sha256"] = hashlib.sha256(BODY).hexdigest()
    dest = Path(cfg["post45"]["dest"])
    dest.parent.mkdir(parents=True)
    dest.write_bytes(BODY + b"edited\n")
    with pytest.raises(fetch.FetchError):
        collect_post45.run(cfg, today=TODAY, sleep=sleeper)
    assert server.requests == []


# ---------------------------------------------------------------- Wikipedia

def wp_responder(missing=()):
    def respond(r):
        title = r.query["titles"]
        year = int(title[-4:])
        if year in missing:
            page = {"ns": 0, "title": title, "missing": True}
        else:
            page = {"pageid": 1000 + year, "ns": 0, "title": title,
                    "revisions": [{"revid": 5000 + year, "parentid": 1, "timestamp": f"{year}-12-30T10:00:00Z",
                                   "slots": {"main": {"contentmodel": "wikitext", "content": f"table {year}"}}}]}
        return Reply.json({"batchcomplete": True, "query": {"pages": [page]}})
    return respond


def test_wikipedia_years_frozen_closed_and_current(server, cfg, sleeper, tmp_path):
    frozen = tmp_path / "frozen/wikipedia"
    frozen.mkdir(parents=True)
    for y in (2021, 2022):
        (frozen / f"{y}.json").write_text('{"kept": true}', encoding="utf-8")
    old_raw = tmp_path / "raw/wikipedia/2024.json"          # fetched as "last year" in 2025, never frozen
    old_raw.parent.mkdir(parents=True)
    old_raw.write_text('{"old": true}', encoding="utf-8")
    server.add("/w/api.php", wp_responder())
    summary = collect_wikipedia.run(cfg, today=TODAY, sleep=sleeper)
    assert summary == {"years": {"2021": "frozen", "2022": "frozen", "2023": "frozen_now",
                                 "2024": "frozen_now", "2025": "fetched", "2026": "fetched"}}
    reqs = server.requests_for("/w/api.php")
    assert [r.query["titles"] for r in reqs] == [TITLE.format(year=y) for y in (2023, 2024, 2025, 2026)]
    for r in reqs:
        assert r.query["action"] == "query" and r.query["prop"] == "revisions"
        assert r.query["rvprop"] == "ids|timestamp|content" and r.query["rvslots"] == "main"
        assert r.query["format"] == "json" and r.query["formatversion"] == "2"
    assert sleeper.calls == [WP_PAUSE] * 3
    assert (frozen / "2021.json").read_text() == '{"kept": true}'
    page = json.loads((frozen / "2023.json").read_text())
    assert page["year"] == 2023 and page["title"] == TITLE.format(year=2023)
    assert page["pageid"] == 3023 and page["revid"] == 7023 and page["timestamp"] == "2023-12-30T10:00:00Z"
    assert page["wikitext"] == "table 2023" and page["fetched_at"]
    raw = tmp_path / "raw/wikipedia"
    assert sorted(p.name for p in raw.glob("*.json")) == ["2025.json", "2026.json"]
    assert json.loads((raw / "2026.json").read_text())["wikitext"] == "table 2026"
    assert no_part_files(tmp_path)


def test_wikipedia_missing_current_year_is_nothing_new(server, cfg, sleeper, tmp_path):
    cfg["wikipedia"]["first_year"] = 2025
    raw = tmp_path / "raw/wikipedia"
    raw.mkdir(parents=True)
    (raw / "2027.json").write_text("{}", encoding="utf-8")
    server.add("/w/api.php", wp_responder(missing={2027}))
    summary = collect_wikipedia.run(cfg, today=dt.date(2027, 1, 5), sleep=sleeper)
    assert summary == {"years": {"2025": "frozen_now", "2026": "fetched", "2027": "missing"}}
    assert not (raw / "2027.json").exists()


def test_wikipedia_missing_earlier_year_is_error(server, cfg, sleeper):
    cfg["wikipedia"]["first_year"] = 2024
    server.add("/w/api.php", wp_responder(missing={2025}))
    with pytest.raises(fetch.FetchError):
        collect_wikipedia.run(cfg, today=TODAY, sleep=sleeper)


def test_wikipedia_freeze(cfg, tmp_path):
    raw, frozen = tmp_path / "raw/wikipedia", tmp_path / "frozen/wikipedia"
    raw.mkdir(parents=True)
    (raw / "2025.json").write_text('{"year": 2025}', encoding="utf-8")
    collect_wikipedia.freeze(2025, cfg)
    assert not (raw / "2025.json").exists()
    assert (frozen / "2025.json").read_text() == '{"year": 2025}'
    with pytest.raises(fetch.FetchError):          # raw one is gone now
        collect_wikipedia.freeze(2025, cfg)
    (raw / "2025.json").write_text('{"year": 2025, "new": 1}', encoding="utf-8")
    with pytest.raises(fetch.FetchError):          # frozen one exists
        collect_wikipedia.freeze(2025, cfg)
    assert (frozen / "2025.json").read_text() == '{"year": 2025}'


# ---------------------------------------------------------------- Pageviews

ARTICLES = [("Carrie (novel)", "", ""), ("Christine (King novel)", "2023-11", ""),
            ("Christine (novel)", "", "2023-11"), ("11/22/63", "", ""), ("'Salem's Lot", "", ""),
            ("Carrie (novel)", "", "")]


def pv_path(article):
    return "/pv/" + quote(article.replace(" ", "_"), safe="") + "/monthly/2015070100/2026111100"


def test_pageviews_each_article_once_encoded(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/articles.csv", ["article", "from", "to"], ARTICLES)
    for a in ("Carrie (novel)", "Christine (King novel)", "Christine (novel)", "11/22/63"):
        server.add_json(pv_path(a), {"items": [
            {"article": a, "granularity": "monthly", "timestamp": "2015070100", "views": 10},
            {"article": a, "granularity": "monthly", "timestamp": "2015080100", "views": 12}]})
    summary = collect_pageviews.run(cfg, today=TODAY, sleep=sleeper)  # 'Salem's Lot -> unknown path -> 404
    assert summary == {"articles": 5, "not_found": 1}
    assert [r.path for r in server.requests] == [pv_path(a) for a in (
        "Carrie (novel)", "Christine (King novel)", "Christine (novel)", "11/22/63", "'Salem's Lot")]
    assert "11%2F22%2F63" in server.requests[3].path and "%27Salem%27s_Lot" in server.requests[4].path
    assert sleeper.calls == [PV_PAUSE] * 4
    raw = tmp_path / "raw/pageviews"
    got = json.loads((raw / f"{key('11/22/63')}.json").read_text())
    assert got["article"] == "11/22/63" and got["not_found"] is False and got["fetched_at"]
    assert got["items"] == [["2015-07", 10], ["2015-08", 12]]
    lot = json.loads((raw / f"{key(chr(39) + 'Salem' + chr(39) + 's Lot')}.json").read_text())
    assert lot["not_found"] is True and lot["items"] == []
    assert no_part_files(tmp_path)


def test_pageviews_empty_list_is_error(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/articles.csv", ["article", "from", "to"], [])
    with pytest.raises(fetch.FetchError):
        collect_pageviews.run(cfg, today=TODAY, sleep=sleeper)


def test_pageviews_refusal_is_retried_not_skipped(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/articles.csv", ["article", "from", "to"], [("Holly (novel)", "", "")])
    server.add_json(pv_path("Holly (novel)"), {"items": []})
    server.script(pv_path("Holly (novel)"), [Reply(429), Reply(429)])
    with pytest.raises(fetch.FetchError):
        collect_pageviews.run(cfg, today=TODAY, sleep=sleeper)
    assert not (tmp_path / "raw/pageviews" / f"{key('Holly (novel)')}.json").exists()


# ---------------------------------------------------------------- Moves

def test_moves_follow_continue_and_keep_only_moves(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/articles.csv", ["article", "from", "to"], ARTICLES[:3])
    pages = {
        ("Carrie (novel)", None): {"query": {"pages": [{"title": "Carrie (novel)", "revisions": [
            {"timestamp": "2024-01-01T00:00:00Z", "comment": "typo"}]}]}},
        ("Christine (King novel)", None): {"continue": {"rvcontinue": "abc|1", "continue": "||"},
            "query": {"pages": [{"title": "Christine (King novel)", "revisions": [
                {"timestamp": "2023-11-10T17:16:06Z",
                 "comment": "J moved page [[Christine (1983 novel)]] to [[Christine (King novel)]]: by author"},
                {"timestamp": "2023-11-10T17:12:00Z", "comment": "fix"}]}]}},
        ("Christine (King novel)", "abc|1"): {"query": {"pages": [{"title": "Christine (King novel)", "revisions": [
            {"timestamp": "2023-11-10T17:11:39Z",
             "comment": "J moved page [[Christine (novel)]] to [[Christine (1983 novel)]]: two novels"},
            {"timestamp": "2010-01-01T00:00:00Z"}]}]}},
    }
    server.add("/w/api.php", lambda r: Reply.json(pages[(r.query["titles"], r.query.get("rvcontinue"))]))
    summary = collect_moves.run(cfg, today=TODAY, sleep=sleeper)
    assert summary == {"articles": 2, "moves": 2}
    reqs = server.requests
    assert [(r.query["titles"], r.query.get("rvcontinue")) for r in reqs] == [
        ("Carrie (novel)", None), ("Christine (King novel)", None), ("Christine (King novel)", "abc|1")]
    assert reqs[2].query["continue"] == "||"
    assert all(r.query["rvprop"] == "timestamp|comment" and r.query["rvlimit"] == "max" for r in reqs)
    assert sleeper.calls == [MV_PAUSE] * 2
    got = json.loads((tmp_path / "raw/moves" / f"{key('Christine (King novel)')}.json").read_text())
    assert got["article"] == "Christine (King novel)" and got["fetched_at"]
    assert got["moves"] == [
        {"timestamp": "2023-11-10T17:16:06Z", "old": "Christine (1983 novel)", "new": "Christine (King novel)"},
        {"timestamp": "2023-11-10T17:11:39Z", "old": "Christine (novel)", "new": "Christine (1983 novel)"}]
    carrie = json.loads((tmp_path / "raw/moves" / f"{key('Carrie (novel)')}.json").read_text())
    assert carrie["moves"] == []


def test_moves_missing_page_is_error(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/articles.csv", ["article", "from", "to"], [("Nope", "", "")])
    server.add_json("/w/api.php", {"query": {"pages": [{"title": "Nope", "missing": True}]}})
    with pytest.raises(fetch.FetchError):
        collect_moves.run(cfg, today=TODAY, sleep=sleeper)


# ---------------------------------------------------------------- Seattle

AUTHORS = [("Stephen King", "king", ""), ("Chizmar, Richard, 1965-", "coauthor", "Gwendy"),
           ("O'Nan, Stewart", "coauthor", "Faithful"), ("King, Stephen Michael", "excluded", "namesake")]
SPL_ROWS = [{"title": f"T{i}", "creator": "Stephen King", "materialtype": "EBOOK", "usageclass": "Digital",
             "checkouttype": "OverDrive", "checkoutyear": "2025", "checkoutmonth": "1", "checkouts": str(i)}
            for i in range(5)]


def test_seattle_meta_where_and_paging(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/seattle_authors.csv", ["creator", "status", "note"], AUTHORS)
    server.add_json("/api/views/x.json", {"id": "x", "rowsUpdatedAt": 1788700758})
    server.add("/resource/x.json", lambda r: Reply.json(
        SPL_ROWS[int(r.query["$offset"]):int(r.query["$offset"]) + int(r.query["$limit"])]))
    summary = collect_seattle.run(cfg, today=TODAY, sleep=sleeper)
    assert summary == {"rows": 5, "pages": 3, "rows_updated_at": 1788700758}
    reqs = server.requests_for("/resource/x.json")
    assert [r.query["$offset"] for r in reqs] == ["0", "2", "4"]
    cols = "title,creator,materialtype,usageclass,checkouttype,checkoutyear,checkoutmonth"
    for r in reqs:
        assert r.query["$select"] == cols + ",sum(checkouts) as checkouts"
        assert r.query["$group"] == cols and r.query["$order"] == cols and r.query["$limit"] == "2"
        assert r.query["$where"] == (
            "upper(creator) like 'KING, STEPHEN%' or upper(creator) like 'STEPHEN KING%' or "
            "upper(creator) like 'BACHMAN, RICHARD%' or upper(creator) like 'RICHARD BACHMAN%' or "
            "creator = 'Chizmar, Richard, 1965-' or creator = 'O''Nan, Stewart'")
    assert sleeper.calls == [SPL_PAUSE] * 3          # meta -> page 1 -> page 2 -> page 3
    raw = tmp_path / "raw/seattle"
    assert json.loads((raw / "meta.json").read_text()) == {"id": "x", "rowsUpdatedAt": 1788700758}
    got = json.loads((raw / "checkouts.json").read_text())
    assert got["rows"] == SPL_ROWS and got["rows_updated_at"] == 1788700758 and got["fetched_at"]
    assert no_part_files(tmp_path)


def test_seattle_full_last_page_asks_once_more(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/seattle_authors.csv", ["creator", "status", "note"], AUTHORS[:1])
    server.add_json("/api/views/x.json", {"rowsUpdatedAt": 1})
    rows = SPL_ROWS[:4]
    server.add("/resource/x.json", lambda r: Reply.json(rows[int(r.query["$offset"]):int(r.query["$offset"]) + 2]))
    assert collect_seattle.run(cfg, today=TODAY, sleep=sleeper)["pages"] == 3
    assert "creator =" not in server.requests_for("/resource/x.json")[0].query["$where"]


def test_seattle_no_rows_is_error(server, cfg, sleeper, tmp_path):
    write_csv(tmp_path / "ref/seattle_authors.csv", ["creator", "status", "note"], AUTHORS)
    server.add_json("/api/views/x.json", {"rowsUpdatedAt": 1})
    server.add_json("/resource/x.json", [])
    with pytest.raises(fetch.FetchError):
        collect_seattle.run(cfg, today=TODAY, sleep=sleeper)


# ---------------------------------------------------------------- CLI

def test_run_all_order_and_stop_on_error(monkeypatch, cfg):
    calls = []
    for name, mod in [("post45", collect_post45), ("wikidata", collect_wikidata),
                      ("wikipedia", collect_wikipedia), ("pageviews", collect_pageviews),
                      ("moves", collect_moves), ("seattle", collect_seattle)]:
        monkeypatch.setattr(mod, "run", lambda c, today=None, sleep=None, n=name: calls.append(n) or {"n": n})
    out = collect.run_all(["seattle", "post45", "wikipedia"], cfg, today=TODAY)
    assert calls == ["post45", "wikipedia", "seattle"]
    assert out == [("post45", {"n": "post45"}), ("wikipedia", {"n": "wikipedia"}), ("seattle", {"n": "seattle"})]

    def boom(c, today=None, sleep=None):
        raise fetch.FetchError("wikidata down")
    monkeypatch.setattr(collect_wikidata, "run", boom)
    calls.clear()
    with pytest.raises(fetch.FetchError):
        collect.run_all(["post45", "wikidata", "wikipedia"], cfg, today=TODAY)
    assert calls == ["post45"]


def test_main_default_skips_moves_and_exits_1_on_error(monkeypatch, capsys):
    calls = []
    for name, mod in [("post45", collect_post45), ("wikidata", collect_wikidata),
                      ("wikipedia", collect_wikipedia), ("pageviews", collect_pageviews),
                      ("moves", collect_moves), ("seattle", collect_seattle)]:
        monkeypatch.setattr(mod, "run", lambda c, today=None, sleep=None, n=name: calls.append(n) or {"n": n})
    assert collect.main([]) == 0
    assert calls == ["post45", "wikidata", "wikipedia", "pageviews", "seattle"]
    calls.clear()
    assert collect.main(["--only", "moves"]) == 0 and calls == ["moves"]

    def boom(c, today=None, sleep=None):
        raise fetch.FetchError("seattle down")
    monkeypatch.setattr(collect_seattle, "run", boom)
    assert collect.main(["--only", "seattle"]) == 1
    assert "seattle down" in capsys.readouterr().err
