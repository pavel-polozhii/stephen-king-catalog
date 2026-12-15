"""Contract tests for src/refresh.py (docs/refresh.md) on the committed sample.

Collecting is replaced by "do nothing" (the sample is the collected state); the Google writer is
replaced by fakes that record their calls. Every run works on a temporary copy of the sample.
On the sample, 2025 is a raw 52-week page and 2026 a raw 44-week page; 2021-2024 are frozen.
"""
import copy
import csv
import datetime as dt
import json
import shutil
from pathlib import Path

import pytest

from src import collect_wikipedia, fetch, settings

refresh = pytest.importorskip("src.refresh", reason="the weekly run is not built yet (docs/refresh.md)")

SAMPLE = Path(__file__).resolve().parent / "fixtures/sample"
TODAY = dt.date(2026, 11, 11)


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


class Writer:
    """Fake Google side: records open_book targets and write calls."""

    def __init__(self, fail=False):
        self.opened, self.written, self.fail = [], [], fail

    def open_book(self, cfg, target):
        self.opened.append(target)
        return f"book:{target}"

    def write(self, book, tables, cfg, run_id):
        if self.fail:
            raise RuntimeError("sheet refused")
        self.written.append((book, run_id))
        return []


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "repo"
    shutil.copytree(SAMPLE, r)
    return r


def deps(writer=None, collected=None, frozen=None):
    writer = writer or Writer()
    calls = collected if collected is not None else []

    def collect(names, cfg, today=None, sleep=None, report=None):
        calls.append(list(names))
        return []

    d = {"collect": collect, "open_book": writer.open_book, "write": writer.write,
         "read_tables": lambda cfg, sheets_dir=None: {"meta": [["key", "value"]]}}
    if frozen is not None:
        d["freeze"] = lambda year, cfg: (frozen.append(year), collect_wikipedia.freeze(year, cfg))[1]
    return d


def run(root, today=TODAY, **kw):
    kw.setdefault("target", "test")
    kw.setdefault("write_enabled", False)
    kw.setdefault("live_write", False)
    now = dt.datetime.combine(today, dt.time(20, 0), tzinfo=dt.timezone.utc)
    return refresh.run(make_cfg(root), today, now, **kw)


# ---------------------------------------------------------------- compare, letter, stale

def test_compare():
    before = [{"wikidata_id": "Q1", "weeks_no1_n": "4"}, {"wikidata_id": "Q2", "weeks_no1_n": "0"}]
    assert refresh.compare(None, before) == []
    assert refresh.compare(before, [{"wikidata_id": "Q1", "weeks_no1_n": 4},
                                    {"wikidata_id": "Q2", "weeks_no1_n": 1}]) == []
    lost = refresh.compare(before, [{"wikidata_id": "Q1", "weeks_no1_n": 4}])
    assert len(lost) == 1 and "Q2" in lost[0]
    fewer = refresh.compare(before, [{"wikidata_id": "Q1", "weeks_no1_n": 3}, {"wikidata_id": "Q2", "weeks_no1_n": 0}])
    assert len(fewer) == 1 and "Q1" in fewer[0]


def test_letter_lines_order_and_format():
    cands = [{"kind": "seattle_title", "key": "holli", "detail": "3"},
             {"kind": "book", "key": "Q9", "detail": "New Novel"},
             {"kind": "release", "key": "Q8", "detail": "New Film"}]
    assert refresh.letter_lines(cands, ["Seattle data is old"]) == [
        "- book: Q9 — New Novel", "- release: Q8 — New Film", "- seattle_title: holli — 3",
        "Seattle data is old"]
    assert refresh.letter_lines([], []) == []


def test_stale():
    assert refresh.stale(dt.date(2026, 10, 7), TODAY, 35) is None
    msg = refresh.stale(dt.date(2026, 10, 6), TODAY, 35)
    assert "2026-10-06" in msg and "2026-11-11" in msg and "36" in msg


# ---------------------------------------------------------------- runs

def test_first_dry_run(root):
    collected = []
    r = run(root, deps=deps(collected=collected))
    assert r.state == "dry_run"
    assert collected == [["post45", "wikidata", "wikipedia", "pageviews", "seattle"]]
    assert sorted(p.name for p in (root / "sheets").glob("*.csv")) == [
        "adaptations.csv", "bestseller_weeks.csv", "books.csv", "cleaning_log.csv", "interest.csv", "meta.csv"]
    assert r.frozen == [2025]                       # after 1 March, 52 weeks: frozen by the first green run
    assert (root / "frozen/wikipedia/2025.json").exists() and not (root / "raw/wikipedia/2025.json").exists()
    text = "\n".join(r.letter)
    assert "first run: nothing to compare with" in text
    assert "- book: Q900000001" in text and "- seattle_title: invented holly gibney novel spelling" in text
    assert any("2026-09-06" in line for line in r.letter)        # Seattle 66 days old > 45: a note
    assert not any("2026-11-01" in line for line in r.letter)    # Wikipedia 10 days old: no note


def test_second_run_compares_with_the_first(root):
    run(root, deps=deps())
    r = run(root, deps=deps())
    assert r.frozen == []
    assert "first run" not in "\n".join(r.letter)


def test_lost_book_against_last_run_is_red(root):
    run(root, deps=deps())
    p = root / "sheets/books.csv"
    with open(p, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rows.append(dict(rows[0], wikidata_id="Q99999999"))
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(refresh.RefreshError) as e:
        run(root, deps=deps())
    assert "Q99999999" in str(e.value)


def test_collect_failure_is_red(root):
    d = deps()

    def boom(names, cfg, today=None, sleep=None, report=None):
        raise fetch.FetchError("wikidata refused")
    d["collect"] = boom
    with pytest.raises(refresh.RefreshError):
        run(root, deps=d)


def test_prepare_problem_is_red_and_writes_nothing(root):
    p = root / "raw/wikipedia/2026.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["wikitext"] = doc["wikitext"].replace("==Fiction==", "==Other==")
    p.write_text(json.dumps(doc), encoding="utf-8")
    w = Writer()
    with pytest.raises(refresh.RefreshError):
        run(root, deps=deps(w), write_enabled=True)
    assert not (root / "sheets").exists() and w.written == []
    assert (root / "raw/wikipedia/2025.json").exists()          # a red run freezes nothing


# ---------------------------------------------------------------- writing

def test_test_target_writes_the_test_sheet(root):
    w = Writer()
    r = run(root, deps=deps(w), write_enabled=True, target="test")
    assert r.state == "written" and w.opened == ["test"] and len(w.written) == 1
    assert w.written[0][1] == "20261111T200000Z"


def test_live_target_without_live_write_does_not_write(root):
    w = Writer()
    r = run(root, deps=deps(w), write_enabled=True, target="live", live_write=False)
    assert r.state == "dry_run" and "live write is off" in r.message and w.written == []


def test_live_target_with_live_write_writes_live(root):
    w = Writer()
    r = run(root, deps=deps(w), write_enabled=True, target="live", live_write=True)
    assert r.state == "written" and w.opened == ["live"]


def test_no_key_never_writes(root):
    w = Writer()
    r = run(root, deps=deps(w), write_enabled=False, target="live", live_write=True)
    assert r.state == "dry_run" and w.opened == []


def test_write_error_is_red(root):
    with pytest.raises(refresh.RefreshError):
        run(root, deps=deps(Writer(fail=True)), write_enabled=True)


# ---------------------------------------------------------------- freezing last year

def test_no_freeze_before_1_march(root):
    frozen = []
    r = run(root, today=dt.date(2026, 2, 27), deps=deps(frozen=frozen))
    assert frozen == [] and r.frozen == []


def test_incomplete_last_year_waits_in_march_and_is_red_in_april(root):
    frozen = []
    r = run(root, today=dt.date(2027, 3, 5), deps=deps(frozen=frozen))      # 2026 has 44 weeks
    assert frozen == []                       # only last year is frozen by the run (older years: the collector)
    assert "2026 has 44 weeks, waiting before freezing" in r.letter
    with pytest.raises(refresh.RefreshError) as e:
        run(root, today=dt.date(2027, 4, 2), deps=deps(frozen=frozen))
    assert "2026 still has 44 weeks, cannot freeze" in str(e.value)


def test_no_page_for_the_new_year_is_a_note_after_january(root):
    r = run(root, today=dt.date(2027, 2, 3), deps=deps())
    assert "no Wikipedia page for 2027 yet" in r.letter


# ---------------------------------------------------------------- broken inputs (the button)

@pytest.mark.parametrize("name", ["empty_wikidata", "unknown_layout"])
def test_broken_inputs_are_red(root, name):
    collected = []
    with pytest.raises(refresh.RefreshError):
        run(root, deps=deps(collected=collected), broken=name)
    assert collected == []                         # nothing collected in a broken run
    assert not (root / "sheets").exists()          # the working copy is untouched


def test_old_seattle_is_green_with_a_note(root):
    r = run(root, deps=deps(), broken="old_seattle")
    assert r.state == "dry_run" and any("2025-01-01" in line for line in r.letter)
    assert not (root / "sheets").exists() and r.frozen == []
    assert (root / "raw/wikipedia/2025.json").exists()          # a broken run never freezes


def test_broken_run_may_not_target_live(root):
    collected = []
    with pytest.raises(refresh.RefreshError):
        run(root, deps=deps(collected=collected), broken="old_seattle", target="live")
    assert collected == []


def test_unknown_broken_name_is_red(root):
    with pytest.raises(refresh.RefreshError):
        run(root, deps=deps(), broken="no_such_case")


# ---------------------------------------------------------------- CLI

def test_cli_last_line_and_letter_file(root, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(settings, "load", lambda path=None: make_cfg(root))
    monkeypatch.setattr(refresh, "DEFAULT_DEPS", dict(refresh.DEFAULT_DEPS, **deps()))
    monkeypatch.setattr(refresh, "utc_now", lambda: dt.datetime(2026, 11, 11, 20, 0, tzinfo=dt.timezone.utc))
    monkeypatch.setenv("LETTER_FILE", str(tmp_path / "letter.md"))
    monkeypatch.delenv("LIVE_WRITE", raising=False)
    monkeypatch.setenv("GOOGLE_KEY_FILE", str(tmp_path / "no-key.json"))
    assert refresh.main(["--target", "test"]) == 0
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert last == "refresh-result state=dry_run target=test frozen=2025"
    assert "- book: Q900000001" in (tmp_path / "letter.md").read_text(encoding="utf-8")
