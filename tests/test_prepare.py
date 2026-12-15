"""Contract tests for src/prepare.py on the committed sample (docs/prepare.md).

The sample (tests/fixtures/sample/, built by tests/fixtures/make_sample.py) holds real answers of
2026-11-11 for a few dozen books and releases, plus invented rows marked INVENTED. Every expected
number below was recounted from the sample's raw rows by separate short scripts,
not by the code under test, and is written out literally.
"""
import copy
import csv
import datetime as dt
import json
import shutil
from pathlib import Path

import pytest

from src import prepare, settings

SAMPLE = Path(__file__).resolve().parent / "fixtures/sample"
TODAY = dt.date(2026, 11, 11)
NOW = dt.datetime(2026, 11, 11, 20, 0, 0, tzinfo=dt.timezone.utc)
RUN_ID = "20261111T200000Z"


REAL_LOAD = settings.load          # tests replace settings.load; make_cfg keeps the real one


def make_cfg(root):
    c = copy.deepcopy(REAL_LOAD())
    c["wikidata"]["raw_dir"] = str(root / "raw/wikidata")
    c["post45"]["dest"] = str(root / "frozen/post45/nyt_full.tsv")
    c["wikipedia"]["frozen_dir"] = str(root / "frozen/wikipedia")
    c["wikipedia"]["raw_dir"] = str(root / "raw/wikipedia")
    c["pageviews"]["raw_dir"] = str(root / "raw/pageviews")
    c["pageviews"]["articles"] = str(root / "reference/articles.csv")
    c["seattle"]["raw_dir"] = str(root / "raw/seattle")
    c["seattle"]["authors"] = str(root / "reference/seattle_authors.csv")
    c["prepare"]["reference_dir"] = str(root / "reference")
    c["prepare"]["sheets_dir"] = str(root / "sheets")
    return c


@pytest.fixture(scope="module")
def result():
    return prepare.run(make_cfg(SAMPLE), TODAY, RUN_ID, NOW)


@pytest.fixture
def copy_sample(tmp_path):
    root = tmp_path / "sample"
    shutil.copytree(SAMPLE, root)
    return root


def rows(result, table, **match):
    return [r for r in result.tables[table] if all(str(r[k]) == str(v) for k, v in match.items())]


def one(result, table, **match):
    found = rows(result, table, **match)
    assert len(found) == 1, (table, match, found)
    return found[0]


def blank(v):
    return v in ("", None)


# ---------------------------------------------------------------- whole run

def test_sample_has_no_problems_and_six_tables(result):
    assert result.problems == []
    assert list(result.tables) == ["books", "adaptations", "bestseller_weeks", "interest", "cleaning_log", "meta"]


def test_candidates(result):
    got = sorted((c["kind"], c["key"]) for c in result.candidates)
    assert got == sorted([("book", "Q900000001"), ("release", "Q900000002"),
                          ("release_kind", "INVENTED hologram show"),
                          ("seattle_author", "King, Stephen, 1947-2099 INVENTED"),
                          ("seattle_title", "invented holly gibney novel spelling")])


# ---------------------------------------------------------------- books

BOOK_COLUMNS = ["wikidata_id", "title", "year", "kind", "signature", "counts_as_book", "weeks_listed_n",
                "best_rank_n", "weeks_no1_n", "first_no1_week", "adaptations_n", "first_adaptation_year_n", "enwiki",
                "card_note"]


def test_books_rows_and_columns(result):
    books = result.tables["books"]
    assert len(books) == 27
    assert list(books[0]) == BOOK_COLUMNS
    assert sum(1 for b in books if b["counts_as_book"] == "yes") == 24


@pytest.mark.parametrize("qid,listed,best,no1,first", [
    ("Q149552", 38, 1, 4, "1990-05-13"),      # The Stand: 1979 + 1990 editions add up
    ("Q835739", 34, 1, 5, "1981-08-23"),      # Cujo: two title_ids, one misspelt author
    ("Q469889", 10, 1, 3, "2006-02-12"),      # Cell: 9 weeks + the 'ELL' week
    ("Q253925", 25, 1, 4, "1985-04-28"),      # Thinner: listed as Richard Bachman
    ("Q250123", 32, 2, 0, ""),                # Christine: lost by Wikidata, still a row
    ("Q471024", 32, 1, 3, "1982-08-15"),      # Different Seasons
    ("Q623394", 0, "", 0, ""),                # Carrie: 1974, never on the hardcover list
    ("Q897784", 0, "", 0, ""),                # The Plant
    ("Q3219370", 3, 10, 0, ""),               # The Bachman Books (omnibus)
    ("local:dark-tower-1-5", 9, 2, 0, ""),    # box set, only in Post45
])
def test_books_bestseller_columns_until_2020(result, qid, listed, best, no1, first):
    b = one(result, "books", wikidata_id=qid)
    assert (b["weeks_listed_n"], b["best_rank_n"], b["weeks_no1_n"], b["first_no1_week"]) == (
        listed, best if best != "" else b["best_rank_n"], no1, first)
    if best == "":
        assert blank(b["best_rank_n"])


@pytest.mark.parametrize("qid,no1,first", [
    ("Q105473555", 2, "2021-08-22"), ("Q112072533", 1, "2022-09-25"), ("Q120998494", 1, "2023-09-24"),
    ("Q124333108", 1, "2024-06-09"), ("Q131405294", 1, "2025-06-15")])
def test_books_after_2020_only_number_one(result, qid, no1, first):
    b = one(result, "books", wikidata_id=qid)
    assert blank(b["weeks_listed_n"]) and blank(b["best_rank_n"])
    assert (b["weeks_no1_n"], b["first_no1_week"]) == (no1, first)


def test_book_row_in_full(result):
    row = dict(one(result, "books", wikidata_id="Q253925"))
    row["first_adaptation_year_n"] = row["first_adaptation_year_n"] or ""
    assert row == {
        "wikidata_id": "Q253925", "title": "Thinner", "year": 1984, "kind": "novel", "signature": "Bachman",
        "counts_as_book": "yes", "weeks_listed_n": 25, "best_rank_n": 1, "weeks_no1_n": 4,
        "first_no1_week": "1985-04-28", "adaptations_n": 0, "first_adaptation_year_n": "",
        "enwiki": "Thinner (novel)", "card_note": ""}       # its only release (1996) was lost by Wikidata, so no link


@pytest.mark.parametrize("qid,n,first", [
    ("Q623394", 4, 1976),     # Carrie: 1976 + remakes 2002, 2013, 2026; The Rage: Carrie 2 is a sequel
    ("Q602288", 4, 1990),     # It: 1990, Woh, 2017, Chapter Two; Welcome to Derry is a prequel
    ("Q742226", 2, 1989),     # Pet Sematary: 1989, 2019; Bloodlines is a prequel
    ("Q471024", 2, 1986),     # Different Seasons: Stand by Me, The Shawshank Redemption (novellas)
    ("Q874295", 2, 2007),     # Skeleton Crew: The Mist film and series
    ("Q753290", 3, 1979),     # 'Salem's Lot
    ("Q280898", 1, 2017),     # the Dark Tower cycle: the 2017 film
    ("Q1472204", 0, ""),      # volume VII gets nothing
    ("Q1189602", 0, ""),      # Just After Sunset (2008) is newer than Tales from the Darkside (1990)
])
def test_books_adaptation_counts(result, qid, n, first):
    b = one(result, "books", wikidata_id=qid)
    assert b["adaptations_n"] == n
    assert (blank(b["first_adaptation_year_n"]) if first == "" else b["first_adaptation_year_n"] == first)


def test_card_note(result):
    assert one(result, "books", wikidata_id="Q149552")["card_note"] == (
        "Bestseller weeks of the 1978 original and the 1990 complete edition, counted together")


def test_cycle_and_omnibus_do_not_count_as_books(result):
    assert one(result, "books", wikidata_id="Q280898")["counts_as_book"] == "no"
    assert one(result, "books", wikidata_id="Q3219370")["counts_as_book"] == "no"


# ---------------------------------------------------------------- adaptations

ADAPT_COLUMNS = ["wikidata_id", "title", "year", "kind", "director", "rt_score_n", "metacritic_n", "book_id",
                 "book_title", "source_title", "via_collection", "relation", "foreign_remake", "enwiki"]


def test_adaptations_rows(result):
    a = result.tables["adaptations"]
    assert len(a) == 27
    assert list(a[0]) == ADAPT_COLUMNS
    assert {r["wikidata_id"] for r in a} >= {"Q1637939"}          # known release lost by Wikidata stays


def test_adaptation_row_in_full(result):
    assert one(result, "adaptations", wikidata_id="Q172241") == {
        "wikidata_id": "Q172241", "title": "The Shawshank Redemption", "year": 1994, "kind": "film",
        "director": "Frank Darabont", "rt_score_n": 89, "metacritic_n": 82, "book_id": "Q471024",
        "book_title": "Different Seasons", "source_title": "Rita Hayworth and Shawshank Redemption",
        "via_collection": "yes", "relation": "adaptation", "foreign_remake": "no",
        "enwiki": "The Shawshank Redemption"}


@pytest.mark.parametrize("qid,book,via,source,relation", [
    ("Q162672", "Q623394", "no", "Carrie", "adaptation"),
    ("Q532461", "Q623394", "no", "Carrie", "sequel"),
    ("Q494722", "Q471024", "yes", "The Body", "adaptation"),
    ("Q695209", "Q874295", "yes", "The Mist", "adaptation"),
    ("Q21647114", "Q280898", "no", "The Dark Tower", "adaptation"),
    ("Q17137755", "Q602288", "no", "It", "remake"),
    ("Q744102", "", "no", "The Crate", "adaptation"),
    ("Q387603", "", "no", "The Cat from Hell", "adaptation"),
    ("Q1637939", "", "no", "", "adaptation"),     # lost by Wikidata: no sources, no book
])
def test_adaptation_links(result, qid, book, via, source, relation):
    a = one(result, "adaptations", wikidata_id=qid)
    assert (a["book_id"] or "", a["via_collection"], a["source_title"] or "", a["relation"]) == (
        book, via, source, relation)
    if not book:
        assert a["book_title"] == "story / not among books"


def test_scores_latest_tomatometer_and_metascore(result):
    a = one(result, "adaptations", wikidata_id="Q162672")
    assert (a["rt_score_n"], a["metacritic_n"], a["director"]) == (94, 86, "Brian De Palma")
    new = one(result, "adaptations", wikidata_id="Q133852728")
    assert blank(new["rt_score_n"]) and blank(new["metacritic_n"])


def test_lost_release_has_no_answer_fields(result):
    a = one(result, "adaptations", wikidata_id="Q1637939")
    assert (a["title"], a["year"], a["kind"]) == ("Thinner", 1996, "film")
    assert blank(a["director"]) and blank(a["rt_score_n"]) and blank(a["enwiki"])


def test_foreign_remake_marked(result):
    assert one(result, "adaptations", wikidata_id="Q17137755")["foreign_remake"] == "yes"


# ---------------------------------------------------------------- bestseller weeks

def test_bestseller_weeks(result):
    w = result.tables["bestseller_weeks"]
    assert list(w[0]) == ["book_id", "title", "week", "year", "rank_n", "list", "source"]
    assert len(w) == 366
    assert len(rows(result, "bestseller_weeks", list="hardcover")) == 360
    assert len(rows(result, "bestseller_weeks", list="combined")) == 6
    ell = one(result, "bestseller_weeks", book_id="Q469889", week="2006-04-09")
    assert (ell["rank_n"], ell["title"], ell["source"]) == (10, "Cell", "post45")
    holly = one(result, "bestseller_weeks", book_id="Q120998494")
    assert (holly["week"], holly["year"], holly["rank_n"], holly["list"], holly["source"]) == (
        "2023-09-24", 2023, 1, "combined", "wikipedia")
    assert all(r["book_id"] for r in rows(result, "bestseller_weeks", list="hardcover"))  # no Kingsolver, no Laurie R. King


# ---------------------------------------------------------------- interest

def test_interest_columns_and_rows(result):
    i = result.tables["interest"]
    assert list(i[0]) == ["item_id", "item_kind", "month", "views_n", "checkouts_print_n", "checkouts_ebook_n",
                          "checkouts_audio_n", "checkouts_other_n", "checkouts_translated_n",
                          "in_last12_views", "in_last12_checkouts"]
    assert len(i) == 6607
    assert rows(result, "interest", month="2026-11") == []                     # partial month dropped
    assert rows(result, "interest", item_id="Q3219370") == []                  # omnibus: no interest


@pytest.mark.parametrize("item,month,views", [
    ("Q250123", "2023-10", 20363),   # Christine under its old name "Christine (novel)"
    ("Q250123", "2023-11", 8553),    # the month of the move: both names
    ("Q250123", "2023-12", 7817),
    ("Q120998494", "2026-10", 9791),
    ("Q280898", "2026-10", 76475),
    ("Q133852728", "2026-10", 2378157),
])
def test_views(result, item, month, views):
    assert one(result, "interest", item_id=item, month=month)["views_n"] == views


def test_checkouts_by_kind(result):
    h = one(result, "interest", item_id="Q120998494", month="2026-08")
    assert (h["checkouts_print_n"], h["checkouts_ebook_n"], h["checkouts_audio_n"], h["checkouts_other_n"],
            h["checkouts_translated_n"]) == (5, 11, 6, 0, 0)
    f = one(result, "interest", item_id="Q112072533", month="2025-06")
    assert (f["checkouts_print_n"], f["checkouts_ebook_n"], f["checkouts_audio_n"], f["checkouts_translated_n"]) == (
        7, 10, 20, 2)
    t = one(result, "interest", item_id="Q253925", month="2025-03")       # Thinner, Bachman spellings
    assert (t["checkouts_ebook_n"], t["checkouts_audio_n"]) == (2, 4)
    d = one(result, "interest", item_id="Q471024", month="2024-03")       # audio of a novella -> collection
    assert d["checkouts_audio_n"] == 7


def test_checkout_totals(result):
    def total(item, col):
        return sum(r[col] for r in rows(result, "interest", item_id=item))
    assert [total("Q112072533", c) for c in ("checkouts_print_n", "checkouts_ebook_n", "checkouts_audio_n",
                                              "checkouts_translated_n")] == [908, 4069, 3735, 59]
    assert [total("Q120998494", c) for c in ("checkouts_print_n", "checkouts_ebook_n", "checkouts_audio_n")] == [
        671, 2835, 2850]
    assert [total("Q29344617", c) for c in ("checkouts_print_n", "checkouts_audio_n")] == [524, 696]


def test_windows_are_per_source(result):
    holly = rows(result, "interest", item_id="Q120998494")
    views = [r for r in holly if r["in_last12_views"] == "yes"]
    assert sorted(r["month"] for r in views)[0] == "2025-11" and sorted(r["month"] for r in views)[-1] == "2026-10"
    assert sum(r["views_n"] for r in views) == 107475
    chk = [r for r in holly if r["in_last12_checkouts"] == "yes"]
    assert min(r["month"] for r in chk) >= "2025-09" and max(r["month"] for r in chk) == "2026-08"
    assert sum(r["checkouts_print_n"] + r["checkouts_ebook_n"] + r["checkouts_audio_n"] + r["checkouts_other_n"]
               for r in chk) == 332
    assert all(r["in_last12_checkouts"] == "no" for r in holly if r["month"] in ("2026-09", "2026-10"))


# ---------------------------------------------------------------- cleaning log

def log(result):
    return {(r["source"], r["step"], r["reason"]): r["rows_n"] for r in result.tables["cleaning_log"]}


def test_cleaning_log_sums(result):
    got = log(result)
    by = {}
    for (source, step, reason), n in got.items():
        by.setdefault((source, step), {})[reason] = n
    expected = {
        ("wikidata_books", "arrived"): 49, ("wikidata_books", "kept"): 25,
        ("wikidata_books", "dropped", "part_of_collection"): 19, ("wikidata_books", "dropped", "excluded"): 2,
        ("wikidata_books", "dropped", "edition"): 2, ("wikidata_books", "dropped", "candidate"): 1,
        ("wikidata_books", "known_missing"): 1,
        ("wikidata_adaptations", "arrived"): 31, ("wikidata_adaptations", "kept"): 26,
        ("wikidata_adaptations", "dropped", "excluded"): 3, ("wikidata_adaptations", "dropped", "candidate"): 1,
        ("wikidata_adaptations", "dropped", "not_release_kind"): 1, ("wikidata_adaptations", "known_missing"): 1,
        ("post45", "arrived"): 366, ("post45", "kept"): 360, ("post45", "dropped", "other_author"): 6,
        ("wikipedia", "arrived"): 305, ("wikipedia", "kept"): 6, ("wikipedia", "dropped", "other_author"): 299,
        ("wikipedia", "note", "week_link_differs"): 1,      # 2021-10-31 links the issue of 2021/10/13
        ("seattle", "rows", "arrived"): 3791, ("seattle", "rows", "kept"): 2573,
        ("seattle", "rows", "namesake"): 531, ("seattle", "rows", "unknown_author"): 1,
        ("seattle", "rows", "unmapped_title"): 1, ("seattle", "rows", "not_a_book"): 684,
        ("seattle", "rows", "coauthor_other_book"): 1,
        ("seattle", "checkouts", "arrived"): 36420, ("seattle", "checkouts", "kept"): 28304,
        ("seattle", "checkouts", "namesake"): 1987, ("seattle", "checkouts", "unknown_author"): 5,
        ("seattle", "checkouts", "unmapped_title"): 7, ("seattle", "checkouts", "not_a_book"): 6114,
        ("seattle", "checkouts", "coauthor_other_book"): 3,
        ("pageviews", "arrived"): 8116, ("pageviews", "kept"): 6284,
        ("pageviews", "dropped", "outside_period"): 1779, ("pageviews", "dropped", "incomplete_month"): 53,
    }
    flat = {}
    for (source, step, reason), n in got.items():
        flat[(source, step, reason) if reason else (source, step)] = n
    for k, v in expected.items():
        assert flat.get(k) == v, (k, flat.get(k), v)


# ---------------------------------------------------------------- meta

def test_meta(result):
    meta = [(r["key"], r["value"]) for r in result.tables["meta"]]
    assert [k for k, _ in meta] == ["run_id", "written_at", "wikidata_fetched_at", "post45_last_week",
                                    "wikipedia_last_week", "wikipedia_revision", "pageviews_last_month",
                                    "seattle_updated_at", "seattle_last_month", "candidates_n"]
    m = dict(meta)
    assert m["run_id"] == RUN_ID and m["written_at"] == "2026-11-11T20:00:00Z"
    assert m["post45_last_week"] == "2018-01-14"
    assert m["wikipedia_last_week"] == "2026-11-01" and m["wikipedia_revision"] == "2026-10-25T17:28:11Z"
    assert m["pageviews_last_month"] == "2026-10"
    assert m["seattle_updated_at"] == "2026-09-06" and m["seattle_last_month"] == "2026-08"
    assert str(m["candidates_n"]) == "5"
    assert m["wikidata_fetched_at"].startswith("2026-11-11")


# ---------------------------------------------------------------- CSV and repeatability

def test_write_tables_and_same_bytes_twice(tmp_path, result):
    prepare.write_tables(result.tables, tmp_path / "a")
    again = prepare.run(make_cfg(SAMPLE), TODAY, RUN_ID, NOW)
    prepare.write_tables(again.tables, tmp_path / "b")
    names = sorted(p.name for p in (tmp_path / "a").glob("*.csv"))
    assert names == ["adaptations.csv", "bestseller_weeks.csv", "books.csv", "cleaning_log.csv",
                     "interest.csv", "meta.csv"]
    for n in names:
        assert (tmp_path / "a" / n).read_bytes() == (tmp_path / "b" / n).read_bytes()
    with open(tmp_path / "a/books.csv", newline="", encoding="utf-8") as f:
        books = list(csv.DictReader(f))
    thinner = next(b for b in books if b["wikidata_id"] == "Q253925")
    assert thinner["weeks_listed_n"] == "25" and thinner["year"] == "1984"
    holly = next(b for b in books if b["wikidata_id"] == "Q120998494")
    assert holly["weeks_listed_n"] == "" and holly["best_rank_n"] == ""
    assert [b["year"] for b in books] == sorted([b["year"] for b in books], key=int)


# ---------------------------------------------------------------- problems (red runs)

def edit_page(root, year, fn):
    folder = "frozen" if (root / f"frozen/wikipedia/{year}.json").exists() else "raw"
    p = root / f"{folder}/wikipedia/{year}.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["wikitext"] = fn(doc["wikitext"])
    p.write_text(json.dumps(doc), encoding="utf-8")


def test_unknown_layout_is_a_problem(copy_sample):
    edit_page(copy_sample, 2026, lambda t: t.replace("==Fiction==", "==Fiction books=="))
    r = prepare.run(make_cfg(copy_sample), TODAY, RUN_ID, NOW)
    assert any("2026" in p for p in r.problems)


def test_closed_year_with_a_week_missing_is_a_problem(copy_sample):
    def drop_week(t):
        i = t.index("best-sellers/2023/03/05/")
        start = t.rindex("\n|-", 0, i)
        end = t.index("\n|-", i)
        return t[:start] + t[end:]
    edit_page(copy_sample, 2023, drop_week)
    r = prepare.run(make_cfg(copy_sample), TODAY, RUN_ID, NOW)
    assert any("2023" in p for p in r.problems)


def test_same_week_twice_is_a_problem(copy_sample):
    edit_page(copy_sample, 2026, lambda t: t.replace("{{dts|January 18}}", "{{dts|January 11}}"))
    r = prepare.run(make_cfg(copy_sample), TODAY, RUN_ID, NOW)
    assert any("2026" in p for p in r.problems)


def test_unknown_post45_title_is_a_problem(copy_sample):
    p = copy_sample / "reference/post45_books.csv"
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if not l.startswith("THINNER,")]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    r = prepare.run(make_cfg(copy_sample), TODAY, RUN_ID, NOW)
    assert any("THINNER" in p for p in r.problems)


def test_many_books_lost_by_wikidata_is_a_problem(copy_sample):
    p = copy_sample / "raw/wikidata/books.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["results"]["bindings"] = d["results"]["bindings"][10:]
    p.write_text(json.dumps(d), encoding="utf-8")
    r = prepare.run(make_cfg(copy_sample), TODAY, RUN_ID, NOW)
    assert any(p.startswith("books:") for p in r.problems)


def test_main_writes_nothing_on_a_problem(copy_sample, monkeypatch, capsys):
    edit_page(copy_sample, 2026, lambda t: t.replace("==Fiction==", "==Other=="))
    monkeypatch.setattr(settings, "load", lambda path=None: make_cfg(copy_sample))
    assert prepare.main([]) == 1
    assert not (copy_sample / "sheets").exists() or list((copy_sample / "sheets").glob("*.csv")) == []
    out = capsys.readouterr()
    assert "2026" in out.out + out.err


def test_main_writes_on_green(copy_sample, monkeypatch):
    monkeypatch.setattr(settings, "load", lambda path=None: make_cfg(copy_sample))
    assert prepare.main([]) == 0
    assert len(list((copy_sample / "sheets").glob("*.csv"))) == 6


# ---------------------------------------------------------------- Wikipedia rows without a link

def test_unlinked_king_row_is_a_candidate_and_kept(copy_sample):
    edit_page(copy_sample, 2023, lambda t: t.replace("[[Holly (novel)|Holly]]", "Holly"))
    r = prepare.run(make_cfg(copy_sample), TODAY, RUN_ID, NOW)
    assert r.problems == []
    assert ("no1_book", "Holly") in {(c["kind"], c["key"]) for c in r.candidates}
    row = [w for w in r.tables["bestseller_weeks"] if w["week"] == "2023-09-24"]
    assert len(row) == 1 and blank(row[0]["book_id"]) and row[0]["title"] == "Holly"


def test_unlinked_king_row_found_by_title_table(copy_sample):
    edit_page(copy_sample, 2023, lambda t: t.replace("[[Holly (novel)|Holly]]", "Holly"))
    with open(copy_sample / "reference/wikipedia_titles.csv", "a", encoding="utf-8") as f:
        f.write("Holly,Q120998494,test\n")
    r = prepare.run(make_cfg(copy_sample), TODAY, RUN_ID, NOW)
    assert "no1_book" not in {c["kind"] for c in r.candidates}
    row = [w for w in r.tables["bestseller_weeks"] if w["week"] == "2023-09-24"]
    assert row[0]["book_id"] == "Q120998494"
