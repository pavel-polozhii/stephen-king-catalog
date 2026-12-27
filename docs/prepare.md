# Prepare

## Purpose

Turns the collected answers (`raw/`, `data/frozen/`) and the approved reference tables
(`tests/reference/`) into the six sheet tables (`data/sheets/*.csv`), plus two lists the
weekly run needs: **problems** (the run is red, nothing is written) and **candidates** (new things for
the weekly review issue; the run stays green). Every rule below comes from the project's definitions; every constant from `config/settings.yaml` (`prepare`, `seattle`, `wikipedia`).

## Location

- `src/parse_wikipedia.py` - reads one year's number-one page into week rows.
- `src/prepare.py` - loads everything into DuckDB, runs the SQL files, writes the CSVs.
  CLI: `python -m src.prepare`.
- `sql/*.sql` - one file per sheet table (and per intermediate table they need); run in a fixed order
  listed in `src/prepare.py`. Parsing JSON and wikitext is Python; joining, grouping and counting is SQL.

## API

| Name | Signature | What it does |
|---|---|---|
| `PrepareError` | exception | Input that cannot be read at all (missing file, broken JSON, missing column of a reference table). |
| `parse_wikipedia.weeks` | `weeks(doc, cfg) -> list[Week]` | `doc` = one saved page (`year`, `wikitext`, …). Returns every row of the Fiction table in page order; raises `LayoutError` (subclass of `PrepareError`) when the layout is not recognised (rules below). |
| `Week` | dataclass: `week: str` (`YYYY-MM-DD`), `title: str` (cell text), `link: str \| None` (target of the first `[[…]]` in the title cell, without the `\|label` part), `author: str` (cell text), `link_week: str \| None` (the date of the reference link) | One week of the list. |
| `prepare.run` | `run(cfg, today, run_id, now) -> Result` | Everything below; `today` a `date` (decides the current year and the last complete month), `now` an aware `datetime` for `meta.written_at`. Paths from `cfg` (relative to the repo root unless absolute). |
| `Result` | dataclass: `tables: dict[str, list[dict]]`, `problems: list[str]`, `candidates: list[dict]` | `tables` - the six sheet tables, rows as dicts in column order; `candidates` - `{"kind", "key", "detail"}`. |
| `prepare.write_tables` | `write_tables(tables, out_dir)` | One CSV per table (`<name>.csv`), header row, rules below. |
| `prepare.main` | `main(argv=None) -> int` | `run` with today / UTC now / run id `YYYYMMDDTHHMMSSZ`; prints each problem and candidate; writes the CSVs to `prepare.sheets_dir` only when there are no problems; exit 1 when there are problems, else 0. |

## Inputs

| Input | What is used |
|---|---|
| `raw/wikidata/books.json` | rows: `work`, `workLabel`, `kinds`, `forms`, `firstDate`, `authors`, `enwiki` |
| `raw/wikidata/adaptations.json` | `work`, `workLabel`, `kinds`, `published`, `started`, `directors`, `enwiki` |
| `raw/wikidata/adaptation_sources.json` | `work`, `src`, `srcLabel`, `srcAuthor`, `parent`, `parentDate` |
| `raw/wikidata/adaptation_scores.json` | `work`, `score`, `by`, `method`, `when` |
| `data/frozen/post45/nyt_full.tsv` | tab-separated, header `year week rank title_id title author`, no quoting |
| `data/frozen/wikipedia/<year>.json`, `raw/wikipedia/<year>.json` | one page per year; a year in both → the frozen one |
| `raw/pageviews/<key>.json` | `article`, `items` `[["YYYY-MM", views], …]` |
| `raw/seattle/checkouts.json` | `rows`; `rows_updated_at` (the data set's last update, copied there by the collector from the metadata) |
| `tests/reference/books.csv` | `wikidata_id, title, year, kind, status, part_of, signature, enwiki, card_note, reason`; `status` ∈ `book`, `cycle`, `omnibus`, `part`, `excluded` |
| `tests/reference/adaptations.csv` | `wikidata_id, title, year, kind, status, relation, foreign_remake, book_override, reason`; `status` ∈ `release`, `excluded` |
| `tests/reference/release_kinds.csv` | `label, kind, priority, reason` |
| `tests/reference/post45_books.csv` | `post45_title, wikidata_id, status, reason` |
| `tests/reference/wikipedia_titles.csv` | `link_or_title, wikidata_id, reason` |
| `tests/reference/articles.csv` | `article, from, to, wikidata_id, kind, reason` (`from`/`to` - `YYYY-MM`, inclusive, empty = open) |
| `tests/reference/seattle_authors.csv` | `creator, status, note`; `status` ∈ `king`, `coauthor`, `excluded` |
| `tests/reference/seattle_titles.csv` | `title_key, wikidata_id, translation, reason` (`wikidata_id` empty = not a book) |

`articles.csv` and `seattle_authors.csv` are read from `pageviews.articles` and `seattle.authors` (the
files the collectors use); every other reference table from `prepare.reference_dir`. Collected files from
`wikidata.raw_dir`, `post45.dest`, `wikipedia.frozen_dir` / `wikipedia.raw_dir`, `pageviews.raw_dir`,
`seattle.raw_dir`.

Wikidata values are URIs; an id is the part after the last `/` (`Q123`). Dates are the first 10
characters; a year is the first 4.

## Rules

### Books (sheet `books`)

- Rows: every `books.csv` row with `status` `book`, `cycle` or `omnibus` (in that file, whatever
  Wikidata says now: a known book missing from the answer is still a row, and the log counts it).
- `counts_as_book` = `yes` for `book`, `no` for `cycle` and `omnibus` (the dashboard counts books with
  `yes`).
- `title`, `year`, `kind`, `signature`, `enwiki` - from `books.csv` (the approved list wins over the
  current answer).
- Bestseller columns, from `bestseller_weeks` below, for the book's own `wikidata_id`:
  - `weeks_listed_n` - distinct `hardcover` weeks; `best_rank_n` - lowest `hardcover` rank. For a book
    with `year` > `post45_last_year` both are **empty** (the full list after 2020 is not
    available); for an earlier book never listed: `weeks_listed_n` = 0, `best_rank_n` empty.
  - `weeks_no1_n` - distinct weeks with rank 1 in either list (0 when none); `first_no1_week` - the
    earliest such week (`YYYY-MM-DD`), else empty.
- `adaptations_n` - releases linked to this book whose `relation` is in `counted_relations`;
  `first_adaptation_year_n` - the smallest `year` among them, else empty.
- Columns, in this order: `wikidata_id, title, year, kind, signature, counts_as_book, weeks_listed_n,
  best_rank_n, weeks_no1_n, first_no1_week, adaptations_n, first_adaptation_year_n, enwiki, card_note`.
  `card_note` - from `books.csv` (`card_note`), empty for most books: a line the book card shows (for
  example, THE STAND's two editions).
- Problems: a share of the `book` rows with a `Q` id absent from `books.json` above `max_missing_share` → problem
  (`"books: N of M known books missing from Wikidata"`); `books.json` with zero rows → problem.
- Candidates (`kind` = `book`): every record of `books.json` that is book-like - not of an
  `edition_kinds` kind, and with a form in `candidate_forms` or no form and a kind in
  `candidate_kinds_without_form` - whose id is not in `books.csv` at all (any status).

### Releases (sheet `adaptations`)

- Kind of a candidate: its `kinds` labels looked up in `release_kinds.csv`; labels with an empty `kind`
  are ignored; the label with the smallest `priority` wins; an `excluded` result or no known label →
  not a release. A label not in the file → candidate (`kind` = `release_kind`, `key` = the label).
- Rows: every `adaptations.csv` row with `status` = `release` (known releases stay even if Wikidata
  drops them; same `max_missing_share` problem as books, text `"adaptations: …"`). The sheet `kind` is
  the file's `kind`. Fields that come from the answers (`director`, `enwiki`, scores, sources and so the
  link) are taken from whatever the four answers hold for the id: a release absent from all of them has
  them empty and no book (`book_title` = `prepare.no_book_title`).
- `title`, `year`, `relation`, `foreign_remake` - from the file; `director` - the distinct names of the
  answer's `directors` (split on `|`, first occurrence order; the answer repeats a name once per label
  language), joined by `, `; empty if absent.
- `rt_score_n` - among scores with `by` = `rotten_tomatoes.reviewer` and `method` =
  `rotten_tomatoes.method`, the one with the latest `when` (no `when` sorts first); the integer before
  `%`. `metacritic_n` - the same with `metacritic`, the integer before `/`. Empty if none.
- Link to a book, first rule that gives one:
  1. `book_override` set → that book, `via_collection` = `no`, `source_title` = the book's title;
  2. a source (`src`) that is a `book` in `books.csv` → that book, `via_collection` = `no`;
  3. a source that is a `part` in `books.csv` → its `part_of` book, `via_collection` = `yes`;
  4. a source's `parent` that is a `book` in `books.csv` with `parentDate` year ≤ the release `year`
     (no date counts as not later) → that book, `via_collection` = `yes`;
  5. none → `book_id` empty, `book_title` = `prepare.no_book_title`, `via_collection` = `no`.
  Several hits in one rule → the book with the earliest `year`, then the smaller id. `source_title` =
  the `srcLabel` of the source that gave the link; in rule 5 the first by label of the sources whose
  `srcAuthor` is in `prepare.king_ids` (an anthology film also has other authors' stories:
  Tales from the Darkside → `The Cat from Hell`, not Conan Doyle's `Lot No. 249`), empty if none.
- `book_title` - the linked book's title from `books.csv`; `enwiki` - from the answer, empty if absent.
- Columns, in this order: `wikidata_id, title, year, kind, director, rt_score_n, metacritic_n, book_id,
  book_title, source_title, via_collection, relation, foreign_remake, enwiki`.
- Candidates (`kind` = `release`): every answer record that is a release by the kind rule and not in
  `adaptations.csv` at all.

### Bestseller weeks (sheet `bestseller_weeks`)

- **Post45** (list `hardcover`): rows whose `author` is in `post45_authors`; `title` with `’` replaced
  by `'` is looked up in `post45_books.csv` (`post45_title`); a title not there → problem
  (`"post45: unknown title …"`). One row per book and week, the lowest rank. `source` = `post45`.
- **Wikipedia** (list `combined`): every year file, read by `parse_wikipedia.weeks`. King rows: `author`
  matches `wikipedia_author_pattern`. Book of a King row: the `link` equals a book's `enwiki` in
  `books.csv`, or any `article` of that book in `articles.csv`, or a `link_or_title` in
  `wikipedia_titles.csv`; a row without a link takes the book of an earlier row of the same page with
  the same title text (wiki markup and `''` removed), else `wikipedia_titles.csv` by that text. Not
  found → the row is kept with `book_id` empty and `title` = the text, and a candidate (`kind` =
  `no1_book`, `key` = the text, `detail` = the week). Rank 1, `source` = `wikipedia`.
- Columns: `book_id, title, week, year, rank_n, list, source`; `title` - the book's title from
  `books.csv` (or the page text for an unknown book); `year` - of the week.
- Problems from the pages (each names the year): `LayoutError`; two rows of a year with the same week;
  weeks not 7 days apart in page order; a frozen year whose week count is not in `closed_year_weeks`;
  a week of another year.

### Reading a page (`parse_wikipedia.weeks`)

- The table is the first `{|` … `\n|}` after `wikipedia_section`. No section or no table →
  `LayoutError`.
- Rows are split on lines starting with `|-`; the first part is the header. Cells: every line of a row
  that starts with `|` or `!`, split further on `||` and `!!`. A cell `attrs | text` has an attribute
  part when the text before the first `|` that is outside `[[…]]` and `{{…}}` contains `rowspan=`,
  `colspan=`, `scope=`, `align=`, `style=` or `class=`; otherwise the whole cell is text.
- The header gives the number of columns (5 on every page of 2021–2026, verified). Columns are filled
  left to right; a cell with `rowspan="N"` (quotes optional) also fills that column in the next N−1
  rows - tracked **for each column separately** (for example, 2023 Iron Flame has rowspan 3 on the book and
  6 on the author). A row whose own cells plus carried cells do not make exactly the header's number
  of columns → `LayoutError`.
- Columns by position: 1 date, 2 title, 3 author, last reference. `week` - the date cell read as
  `<Month name> <day>` (inside `{{dts|…}}` or plain; `January 3`, `{{dts|January 2}}`) with the page's
  year; a date cell that cannot be read → the date in `wikipedia_week_link` found in any cell of the row
  (the reference link); neither → `LayoutError`. The link date is a cross-check: `Week.link_week` holds
  it (or `None`), and a row whose link date differs from its cell date is counted (verified 2026-11-11:
  the 2021 page's row of October 31 links the issue of `2021/10/13`, a volunteer's slip).

### Interest (sheet `interest`)

- **Views**: every `articles.csv` row; its file `raw/pageviews/<key>.json` (key = first 16 hex of
  SHA-1 of `article`); items whose month is within the row's `from`…`to`; summed per item
  (`wikidata_id`) and month. Months after the last complete month (the month before `today`) are
  dropped. An item whose `kind` is `book` gets `item_kind` = `book`, else `adaptation`. Items: books
  with status `book` or `cycle` and releases (an omnibus is a reprint and has no interest rows).
- **Checkouts** (books only): Seattle rows whose `creator` has status `king`, or `coauthor` when the
  title's book has a `signature` starting with `prepare.coauthor_signature_prefix`. A creator not in the file that starts (upper
  case) with one of `seattle.creator_prefixes` → candidate (`kind` = `seattle_author`); its rows are
  not counted. Title → `title_key` (below) → `seattle_titles.csv`; key not in the file → candidate
  (`kind` = `seattle_title`, `detail` = checkouts) and not counted; empty `wikidata_id` → not a book,
  not counted. `translation` = `yes` → `checkouts_translated_n`; otherwise by `materialtype` (upper
  case) through `seattle_material_kinds` into `checkouts_print_n`, `checkouts_ebook_n`,
  `checkouts_audio_n`, anything else `checkouts_other_n`. Month = `checkoutyear`-`checkoutmonth`
  (two digits). A row that fails several rules is dropped for the first one in this order:
  `namesake` (creator `excluded`), `unknown_author`, `unmapped_title`, `not_a_book`,
  `coauthor_other_book`.
- `title_key(title)`: Unicode NFKD with combining marks removed; lower case; `’` → `'`; `&` → ` and `;
  cut from the first ` / ` (a slash followed by a space, spaces before it too) or a trailing `/`;
  remove every `[…]` and `(…)`; keep the part before the first `:`; remove `'`; every run of
  characters other than `a-z0-9` → one space; trim. Examples: `Holly:  (unabridged)` → `holly`;
  `Fairy tale : a novel / Stephen King.` → `fairy tale`; `22/11/63 / Stephen King ; traducción …` →
  `22 11 63`; `Después` → `despues`; `Nightmares & Dreamscapes` → `nightmares and dreamscapes`.
- One row per item and month that has a page-view entry (even 0 views) or a counted checkout; columns `item_id, item_kind, month, views_n,
  checkouts_print_n, checkouts_ebook_n, checkouts_audio_n, checkouts_other_n, checkouts_translated_n,
  in_last12_views, in_last12_checkouts`. Counts with no data that month are 0.
- `in_last12_views` = `yes` for the 12 (`window_months`) months ending with the last complete month,
  else `no`; `in_last12_checkouts` = `yes` for the 12 months ending with the newest Seattle month, else
  `no`. Each source has its own window.
- Candidates (`kind` = `rename`, `key` = the item id, `detail` = the new title): an interest item
  whose current Wikidata `enwiki` is not empty and not an `article` of that item in `articles.csv`.

### Cleaning log (sheet `cleaning_log`)

Columns `source, step, reason, rows_n`. For each source the rows that arrived, were kept and were
dropped by reason, so that `arrived = kept + dropped` holds per source:
- `wikidata_books` - arrived: answer rows; kept: rows of `books.csv` status `book`/`cycle`/`omnibus`;
  dropped by reason: `part_of_collection` (status `part`), `excluded` (status `excluded`), and for a
  record not in `books.csv`: `edition` (an `edition_kinds` kind), else `candidate` (book-like), else
  `not_book_like`; plus a separate `known_missing` row (known `book`/`cycle`/`omnibus` rows with a
  Wikidata id - starting with `Q` - absent from the answer; not part of the sum; `local:` rows exist
  only in Post45 and never count as missing). One answer record is one row (the answer has one row per work).
- `wikidata_adaptations` - arrived: answer rows; kept: `release` rows of `adaptations.csv`; dropped:
  `excluded` (status `excluded`), and for a record not in the file: `candidate` (a release by the kind
  rule), else `not_release_kind`; `known_missing` as for books.
- `post45` - arrived: all rows; kept: King rows; dropped: `other_author`.
- `wikipedia` - arrived: all week rows of all years; kept: King rows; dropped: `other_author`; plus a
  separate row `step` = `note`, `reason` = `week_link_differs` (rows whose link date is not their week;
  not part of the sum).
- `seattle` - arrived: rows; kept: counted rows; dropped: `namesake`, `unknown_author`,
  `coauthor_other_book`, `unmapped_title`, `not_a_book`; `rows_n` counts rows, and a second set with
  `step` = `checkouts` counts checkouts the same way.
- `pageviews` - arrived: item-months read; kept: in a period and complete; dropped: `outside_period`,
  `incomplete_month`.

### Meta (sheet `meta`)

`key, value` rows in this order: `run_id`, `written_at` (`now`, UTC, ISO 8601 seconds, `Z`),
`wikidata_fetched_at` (earliest `fetched_at` of the four queries), `post45_last_week`,
`wikipedia_last_week` (newest week of any page), `wikipedia_revision` (revision timestamp of the
current year's page, else of the newest page), `pageviews_last_month`, `seattle_updated_at`
(`rows_updated_at` as UTC ISO date), `seattle_last_month`, `candidates_n`.

## CSV rules

Comma-separated, UTF-8, header row. Every count column ends in `_n` and is an integer or empty;
`year` is an integer; everything else is text. Weeks `YYYY-MM-DD`, months `YYYY-MM`. Rows sorted:
`books` by `year`, `title`; `adaptations` by `year`, `title`, `wikidata_id`; `bestseller_weeks` by
`week`, `list`, `book_id`; `interest` by `item_id`, `month`; `cleaning_log` by `source`, `step`,
`reason`; `meta` in its fixed order. The same inputs give byte-identical files.

## Examples

```bash
.venv/bin/python -m src.prepare
```

## Dependencies

`src/settings.py`, `src/common.py` (paths, article key, atomic writes), DuckDB, the collected files,
`tests/reference/*.csv`.

## Links

The weekly run (a design only, not built) calls `prepare.run`, turns `candidates` into the review issue and
`problems` into a red run. The sheet writer writes `data/sheets/`. Rides' prepare (`nyc-rideshare-analysis`,
`docs/prepare.md`) gave the CSV rules; the rest is new: no rides module joins open records like these.
