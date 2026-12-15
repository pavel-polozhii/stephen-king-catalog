"""Contract tests for src/parse_wikipedia.py (docs/prepare.md, "Reading a page").

Small invented pages copy the real layouts of 2021 (plain cells), 2022 (`!scope=row|{{dts|…}}`) and
2023-2026 (`!scope="row"`, rowspan different per column); the real pages of the sample are read too.
Expected values are written out literally.
"""
import copy
import json
from pathlib import Path

import pytest

from src import parse_wikipedia, prepare, settings

SAMPLE = Path(__file__).resolve().parent / "fixtures/sample"


def ref(y, m, d):
    return (f"<ref>{{{{cite web|url=https://www.nytimes.com/books/best-sellers/{y}/{m:02d}/{d:02d}/"
            f"combined-print-and-e-book-fiction/|title=Combined Print & E-Book Fiction}}}}</ref>")


@pytest.fixture
def cfg():
    return copy.deepcopy(settings.load())


def page(year, table):
    return {"year": year, "wikitext": f"Intro.\n\n==Fiction==\nText.\n\n{table}\n|}}\n\n==Nonfiction==\n{{| class=x\n|}}\n"}


LAYOUT_2021 = """{| class="wikitable sortable" style="text-align: center"
!Date
!Book
!Author
!Publisher
!{{Abbr|Ref.|Reference}}
|-
| January 3
| rowspan="2" | ''[[A Time for Mercy]]''
| rowspan="2" | [[John Grisham]]
| rowspan="2" | [[Doubleday (publisher)|Doubleday]]
| """ + ref(2021, 1, 3) + """
|-
| January 10
| """ + ref(2021, 1, 10) + """
|-
| August 22
| ''[[Billy Summers]]''
| [[Stephen King]]
| [[Scribner (publisher)|Scribner]]
| """ + ref(2021, 8, 22)

LAYOUT_2022 = """{| class="wikitable sortable plainrowheaders"
!scope=col|Issue date
!scope=col|Title
!scope=col|Author(s)
!scope=col|Publisher
!scope=col class=unsortable|Ref.
|-
!scope=row|{{dts|September 25}}
|''[[Fairy Tale (novel)|Fairy Tale]]''||[[Stephen King]]||[[Scribner (publisher)|Scribner]]||""" + ref(2022, 9, 25)

# Book and author with different rowspans (as 2023 Iron Flame): the author cell spans 3 rows, the book
# 2, the third row brings its own book.
LAYOUT_2023 = """{| class="wikitable sortable plainrowheaders"
!scope=col|Issue date
!scope=col|Title
!scope=col|Author(s)
!scope=col|Publisher
!scope=col class=unsortable|{{Ref heading}}
|-
!scope="row"|{{dts|November 19}}
|rowspan="2"|''[[Iron Flame]]''
|rowspan="3"|[[Rebecca Yarros]]
|rowspan="3"|[[Entangled Publishing|Entangled]]
|align="center"|""" + ref(2023, 11, 19) + """
|-
!scope="row"|{{dts|November 26}}
|align="center"|""" + ref(2023, 11, 26) + """
|-
!scope="row"|{{dts|December 3}}
|rowspan="1"|''Fourth Wing''
|align="center"|""" + ref(2023, 12, 3)


def test_layout_2021_plain_cells_and_rowspan(cfg):
    weeks = parse_wikipedia.weeks(page(2021, LAYOUT_2021), cfg)
    assert [(w.week, w.link, w.author) for w in weeks] == [
        ("2021-01-03", "A Time for Mercy", "[[John Grisham]]"),
        ("2021-01-10", "A Time for Mercy", "[[John Grisham]]"),
        ("2021-08-22", "Billy Summers", "[[Stephen King]]")]
    assert weeks[0].title == "''[[A Time for Mercy]]''"


def test_layout_2022_double_bars_and_piped_link(cfg):
    (w,) = parse_wikipedia.weeks(page(2022, LAYOUT_2022), cfg)
    assert (w.week, w.link, w.author) == ("2022-09-25", "Fairy Tale (novel)", "[[Stephen King]]")


def test_layout_2023_rowspan_per_column(cfg):
    weeks = parse_wikipedia.weeks(page(2023, LAYOUT_2023), cfg)
    assert [(w.week, w.link, w.author) for w in weeks] == [
        ("2023-11-19", "Iron Flame", "[[Rebecca Yarros]]"),
        ("2023-11-26", "Iron Flame", "[[Rebecca Yarros]]"),
        ("2023-12-03", None, "[[Rebecca Yarros]]")]
    assert weeks[2].title == "''Fourth Wing''"


def test_no_section_is_layout_error(cfg):
    doc = page(2021, LAYOUT_2021)
    doc["wikitext"] = doc["wikitext"].replace("==Fiction==", "==Novels==")
    with pytest.raises(parse_wikipedia.LayoutError):
        parse_wikipedia.weeks(doc, cfg)
    assert issubclass(parse_wikipedia.LayoutError, prepare.PrepareError)


def test_no_table_is_layout_error(cfg):
    with pytest.raises(parse_wikipedia.LayoutError):
        parse_wikipedia.weeks({"year": 2021, "wikitext": "==Fiction==\nNo table yet.\n"}, cfg)


def test_row_without_week_link_keeps_its_cell_date(cfg):
    doc = page(2021, LAYOUT_2021.replace("best-sellers/2021/01/10/", "best-sellers/archive/"))
    weeks = parse_wikipedia.weeks(doc, cfg)
    assert weeks[1].week == "2021-01-10" and weeks[1].link_week is None


def test_row_with_a_cell_too_many_is_layout_error(cfg):
    doc = page(2022, LAYOUT_2022.replace("||[[Scribner", "||extra||[[Scribner"))
    with pytest.raises(parse_wikipedia.LayoutError):
        parse_wikipedia.weeks(doc, cfg)


def test_row_with_a_cell_missing_is_layout_error(cfg):
    doc = page(2021, LAYOUT_2021.replace("| [[Scribner (publisher)|Scribner]]\n", ""))
    with pytest.raises(parse_wikipedia.LayoutError):
        parse_wikipedia.weeks(doc, cfg)


def real(year):
    folder = "frozen" if (SAMPLE / f"frozen/wikipedia/{year}.json").exists() else "raw"
    return json.loads((SAMPLE / f"{folder}/wikipedia/{year}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("year,count,first,last", [
    (2021, 52, "2021-01-03", "2021-12-26"), (2022, 52, "2022-01-02", "2022-12-25"),
    (2023, 53, "2023-01-01", "2023-12-31"), (2024, 52, "2024-01-07", "2024-12-29"),
    (2025, 52, "2025-01-05", "2025-12-28"), (2026, 44, "2026-01-04", "2026-11-01")])
def test_real_pages_one_row_per_week(cfg, year, count, first, last):
    weeks = parse_wikipedia.weeks(real(year), cfg)
    assert len(weeks) == count and len({w.week for w in weeks}) == count
    assert weeks[0].week == first and weeks[-1].week == last


@pytest.mark.parametrize("year,king", [
    (2021, [("2021-08-22", "Billy Summers"), ("2021-08-29", "Billy Summers")]),
    (2022, [("2022-09-25", "Fairy Tale (novel)")]),
    (2023, [("2023-09-24", "Holly (novel)")]),
    (2024, [("2024-06-09", "You Like It Darker")]),
    (2025, [("2025-06-15", "Never Flinch")]),
    (2026, [])])
def test_real_pages_king_weeks(cfg, year, king):
    weeks = parse_wikipedia.weeks(real(year), cfg)
    assert [(w.week, w.link) for w in weeks if "Stephen King" in w.author] == king


def test_week_comes_from_the_date_cell_and_the_link_is_kept(cfg):
    weeks = parse_wikipedia.weeks(real(2021), cfg)
    oct31 = [w for w in weeks if w.week == "2021-10-31"]
    assert len(oct31) == 1 and oct31[0].link_week == "2021-10-13"      # a volunteer's slip in the link
    assert sum(1 for w in weeks if w.link_week != w.week) == 1


def test_unreadable_date_cell_falls_back_to_the_link(cfg):
    doc = page(2021, LAYOUT_2021.replace("| January 10\n", "| (see note)\n"))
    weeks = parse_wikipedia.weeks(doc, cfg)
    assert weeks[1].week == "2021-01-10" and weeks[1].link_week == "2021-01-10"


def test_no_cell_date_and_no_link_is_layout_error(cfg):
    doc = page(2021, LAYOUT_2021.replace("| January 10\n", "| (see note)\n")
               .replace("best-sellers/2021/01/10/", "best-sellers/archive/"))
    with pytest.raises(parse_wikipedia.LayoutError):
        parse_wikipedia.weeks(doc, cfg)
