"""Contract tests for docs/write.md (src/write.py) against the fake book in tests/fake_sheets.py.

Shared with the author's other analysis projects (the rideshare tests among them); only the sample tables are
this project's six sheet tables (docs/prepare.md). `interest` is the big table here, so it is the one used in
size tests.
"""
import copy

import pytest

from src import settings
from src import write as w
from tests.fake_sheets import FakeBook

RUN1, RUN2 = "run-1", "run-2"
NAMES = ["books", "adaptations", "bestseller_weeks", "interest", "cleaning_log", "meta"]


@pytest.fixture
def cfg():
    return copy.deepcopy(settings.load())


def tables(run_id, n_area=5, zone_rows=None):
    """Small typed tables in the shape read_tables returns (n_area = rows of interest)."""
    interest = [["item_id", "item_kind", "month", "views_n", "checkouts_print_n", "in_last12_views",
                 "in_last12_checkouts"]]
    for i in range(n_area):
        interest.append(["Q1056431", "book", "2026-07", 1000 + i, 3 + i, "yes", "no"])
    return {
        "books": zone_rows or [["wikidata_id", "title", "year", "kind", "counts_as_book", "weeks_no1_n",
                                "first_no1_week", "first_adaptation_year_n"],
                               ["Q1056431", "Holly", 2023, "novel", "yes", 1, "2023-09-24", ""],
                               ["Q207839", "Carrie", 1974, "novel", "yes", 0, "", 1976]],
        "adaptations": [["wikidata_id", "title", "year", "kind", "rt_score_n", "via_collection"],
                        ["Q162255", "Carrie", 1976, "film", 94, "no"]],
        "bestseller_weeks": [["book_id", "title", "week", "year", "rank_n", "list"],
                             ["Q1056431", "Holly", "2023-09-24", 2023, 1, "combined"]],
        "interest": interest,
        "cleaning_log": [["source", "step", "reason", "rows_n"], ["wikidata", "books", "translation", 20]],
        "meta": [["key", "value"], ["post45_last_week", "2020-12-06"], ["run_id", run_id]],
    }


def trimmed(rows):
    out = []
    for row in rows:
        row = list(row)
        while row and row[-1] == "":
            row.pop()
        out.append(row)
    while out and not out[-1]:
        out.pop()
    return out


def working(book):
    return {n: book.tab(n).grid() for n in NAMES}


def assert_working_equals(book, t):
    for n in NAMES:
        tab = book.tab(n)
        assert tab.grid() == trimmed(t[n]), n
        assert (tab.row_count, tab.col_count) == (len(t[n]), len(t[n][0])), (n, "exact size, no tail")


def switch_calls(book):
    return [d for m, d in book.calls if m == "batch_update" and d["switch"]]


# ---------- read_tables ----------

def test_read_tables_types_and_order(cfg, tmp_path):
    files = {
        "books": "wikidata_id,title,year,kind,counts_as_book,weeks_no1_n,first_no1_week,first_adaptation_year_n\n"
                 "Q1056431,Holly,2023,novel,yes,1,2023-09-24,\n",
        "adaptations": "wikidata_id,title,year,kind,rt_score_n,via_collection\nQ162255,Carrie,1976,film,94,no\n",
        "bestseller_weeks": "book_id,title,week,year,rank_n,list\nQ1056431,Holly,2023-09-24,2023,1,combined\n",
        "interest": "item_id,item_kind,month,views_n,in_last12_views\nQ1056431,book,2026-07,1000,yes\n",
        "cleaning_log": "source,step,reason,rows_n\nwikidata,books,translation,20\n",
        "meta": "key,value\ncandidates_n,0\nrun_id,r1\n",
    }
    for name, text in files.items():
        (tmp_path / f"{name}.csv").write_text(text, encoding="utf-8")
    t = w.read_tables(cfg, str(tmp_path))
    assert list(t) == cfg["sheets"]["tables"]
    assert t["books"][1] == ["Q1056431", "Holly", 2023, "novel", "yes", 1, "2023-09-24", ""]
    assert type(t["books"][1][2]) is int and type(t["books"][1][5]) is int, "year and counts are numbers"
    assert t["adaptations"][1] == ["Q162255", "Carrie", 1976, "film", 94, "no"]
    assert t["bestseller_weeks"][1][2] == "2023-09-24", "the week stays text"
    assert t["interest"][1] == ["Q1056431", "book", "2026-07", 1000, "yes"]
    assert type(t["interest"][1][2]) is str, "the month stays text"
    assert t["cleaning_log"][1] == ["wikidata", "books", "translation", 20]
    assert t["meta"][1] == ["candidates_n", "0"], "meta values stay text"


# ---------- the write ----------

def test_first_write_creates_tabs_and_equals_tables(cfg):
    book, t = FakeBook(), tables(RUN1)
    w.write(book, t, cfg, RUN1)
    assert_working_equals(book, t)
    assert [x.title for x in book.tabs if not x.title.startswith(cfg["sheets"]["stage_prefix"])] == NAMES


def test_drafts_hidden_sized_and_removed(cfg):
    book, t = FakeBook(), tables(RUN1)
    warnings = w.write(book, t, cfg, RUN1)
    assert warnings == []
    prefix = cfg["sheets"]["stage_prefix"]
    assert [x.title for x in book.tabs] == NAMES, "only the working tabs remain after a write"
    assert all(not x.hidden for x in book.tabs)
    first = next(d for m, d in book.calls if m == "batch_update" and not d["switch"])
    props = [r["updateSheetProperties"]["properties"] for r in first["requests"] if "updateSheetProperties" in r]
    sized = {p["sheetId"]: (p["gridProperties"]["rowCount"], p["gridProperties"]["columnCount"], p.get("hidden"))
             for p in props}
    assert len(sized) == len(NAMES)
    assert sorted(v for v in sized.values()) == sorted((len(t[n]), len(t[n][0]), True) for n in NAMES)
    deletes = [r for m, d in book.calls if m == "batch_update" for r in d["requests"] if "deleteSheet" in r]
    assert len(deletes) == len(NAMES)
    assert book.calls[-1][0] == "batch_update" and "deleteSheet" in book.calls[-1][1]["requests"][0]
    assert not any(x.title.startswith(prefix) for x in book.tabs)


def test_draft_removal_failure_is_a_warning(cfg):
    book, t = FakeBook(), tables(RUN1)
    book.fail_delete = True
    warnings = w.write(book, t, cfg, RUN1)
    assert len(warnings) == 1
    assert_working_equals(book, t)


def test_second_write_does_not_duplicate(cfg):
    book, t = FakeBook(), tables(RUN1)
    w.write(book, t, cfg, RUN1)
    t2 = tables(RUN2)
    w.write(book, t2, cfg, RUN2)
    assert_working_equals(book, t2)
    assert len(book.tabs) == len(NAMES), "no extra tabs"


def test_shorter_table_leaves_no_tail(cfg):
    book = FakeBook()
    w.write(book, tables(RUN1, n_area=40), cfg, RUN1)
    t2 = tables(RUN2, n_area=3)
    w.write(book, t2, cfg, RUN2)
    assert_working_equals(book, t2)
    assert book.tab("interest").row_count == 4


def test_every_value_write_is_raw_to_a_draft_and_within_chunk(cfg):
    cfg["sheets"]["chunk_bytes"] = 400
    book, t = FakeBook(), tables(RUN1, n_area=60)
    w.write(book, t, cfg, RUN1)
    updates = [d for m, d in book.calls if m == "values_update"]
    assert len(updates) > len(NAMES), "a big table must be split into several requests"
    prefix = cfg["sheets"]["stage_prefix"]
    for d in updates:
        assert d["params"] == {"valueInputOption": "RAW"}
        assert d["bytes"] <= 400
        assert d["range"].startswith(f"'{prefix}"), "values go only to drafts"
    assert_working_equals(book, t)


def test_single_row_over_chunk_raises(cfg):
    cfg["sheets"]["chunk_bytes"] = 40
    book = FakeBook()
    with pytest.raises(w.WriteError):
        w.write(book, tables(RUN1), cfg, RUN1)


def test_reads_are_unformatted(cfg):
    book = FakeBook()
    w.write(book, tables(RUN1), cfg, RUN1)
    reads = [d for m, d in book.calls if m == "values_get"]
    assert reads and all(d["params"].get("valueRenderOption") == "UNFORMATTED_VALUE" for d in reads)


def test_one_switch_with_every_table(cfg):
    book = FakeBook()
    w.write(book, tables(RUN1), cfg, RUN1)
    sw = switch_calls(book)
    assert len(sw) == 1
    ids = {x.title: x.id for x in book.tabs}
    pasted = {r["copyPaste"]["destination"]["sheetId"] for r in sw[0]["requests"] if "copyPaste" in r}
    assert pasted == {ids[n] for n in NAMES}


def test_month_and_week_stay_text(cfg):
    book = FakeBook()
    w.write(book, tables(RUN1), cfg, RUN1)
    assert book.tab("interest").cells[(1, 2)] == "2026-07"
    assert isinstance(book.tab("interest").cells[(1, 3)], int)
    assert book.tab("bestseller_weeks").cells[(1, 2)] == "2023-09-24"
    assert book.tab("books").cells[(1, 4)] == "yes"


def test_run_id_must_match_meta(cfg):
    book = FakeBook()
    with pytest.raises(w.WriteError):
        w.write(book, tables(RUN1), cfg, RUN2)
    assert book.calls == [], "refused before touching the book"


# ---------- failures keep the working tabs ----------

def prepared_book(cfg):
    book = FakeBook()
    w.write(book, tables(RUN1), cfg, RUN1)
    book.calls.clear()
    book._values_updates = 0
    return book, working(book)


def test_failure_mid_values_keeps_working_tabs(cfg):
    book, before = prepared_book(cfg)
    book.fail_values_update_at = 3
    with pytest.raises(w.WriteError):
        w.write(book, tables(RUN2, n_area=10), cfg, RUN2)
    assert working(book) == before
    assert not switch_calls(book)


def test_corrupted_draft_is_caught_before_switch(cfg):
    book, before = prepared_book(cfg)
    book.corrupt_values_update_at = 2
    with pytest.raises(w.WriteError):
        w.write(book, tables(RUN2), cfg, RUN2)
    assert working(book) == before
    assert not switch_calls(book)


def test_switch_error_keeps_working_tabs(cfg):
    book, before = prepared_book(cfg)
    book.switch_fault = "error"
    with pytest.raises(w.WriteError):
        w.write(book, tables(RUN2), cfg, RUN2)
    assert working(book) == before
    assert len(switch_calls(book)) == 1, "no retry after a non-network error"


def test_switch_timeout_after_apply_is_success_without_retry(cfg):
    book, _ = prepared_book(cfg)
    book.switch_fault = "timeout_after"
    t2 = tables(RUN2)
    w.write(book, t2, cfg, RUN2)
    assert_working_equals(book, t2)
    assert len(switch_calls(book)) == 1
    assert ("values_get", {"range": "'meta'", "params": {"valueRenderOption": "UNFORMATTED_VALUE"}}) in book.calls


def test_switch_timeout_before_apply_retries_once(cfg):
    book, _ = prepared_book(cfg)
    book.switch_fault = "timeout_before"
    t2 = tables(RUN2)
    w.write(book, t2, cfg, RUN2)
    assert_working_equals(book, t2)
    assert len(switch_calls(book)) == 2


def test_switch_timeout_twice_raises_and_keeps_working(cfg):
    book, before = prepared_book(cfg)
    book.switch_fault, book.switch_fault_times = "timeout_before", 2
    with pytest.raises(w.WriteError):
        w.write(book, tables(RUN2), cfg, RUN2)
    assert working(book) == before
    assert len(switch_calls(book)) == 2


# ---------- open_book ----------

def test_open_book_without_key_or_id_raises(cfg, monkeypatch, tmp_path):
    monkeypatch.setenv("GOOGLE_KEY_FILE", str(tmp_path / "missing.json"))
    monkeypatch.setenv(cfg["sheets"]["targets"]["test"], "some-id")
    with pytest.raises(w.WriteError):
        w.open_book(cfg, "test")
    key = tmp_path / "key.json"
    key.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("GOOGLE_KEY_FILE", str(key))
    monkeypatch.delenv(cfg["sheets"]["targets"]["test"], raising=False)
    with pytest.raises(w.WriteError):
        w.open_book(cfg, "test")
    with pytest.raises(w.WriteError):
        w.open_book(cfg, "staging")
