# Index

| Path | What it is |
|---|---|
| `requirements.txt` | Pinned Python packages (same versions as the rides project) |
| `.gitignore` | Raw answers, keys and the local Tableau guide stay out of git |
| `.claude/check.sh` | Test runner: pytest with the project's virtualenv |
| `docs/data-notes.md` | Facts measured on the collected answers; why the definitions are what they are |
| `config/settings.yaml` | Every threshold, address, pause and path |
| `docs/collect.md` | Collectors contract: shared request rules, one collector per source, CLI |
| `queries/books.rq` | Wikidata: candidate books by King or Bachman (kinds, form, date, authors, article) |
| `queries/adaptations.rq` | Wikidata: candidate adaptations (kinds, dates, directors, article) |
| `queries/adaptation_sources.rq` | Wikidata: "based on" sources of each adaptation with their collection |
| `queries/adaptation_scores.rq` | Wikidata: review scores of each adaptation with reviewer, method, date |
| `tests/__init__.py` | Empty; makes `tests/` a package (`from tests.conftest import …`) |
| `tests/conftest.py` | Scripted local HTTP host for every source and the no-network guard |
| `tests/test_fetch.py` | Contract tests for the shared request rules |
| `tests/test_collect.py` | Contract tests for every collector and the CLI |
| `src/__init__.py` | Empty; makes `src/` a package |
| `src/settings.py` | Reads `config/settings.yaml` (copied from rides) |
| `src/fetch.py` | Shared requests: signature, retries, Retry-After, `FetchError`, `get`, `get_json` |
| `src/common.py` | Shared by the collectors: config paths, `.part` + rename writes, article-file key, articles CSV |
| `src/collect_wikidata.py` | Runs every query of `queries/` and saves each answer with its meta |
| `src/collect_post45.py` | Fetches the frozen Post45 bestseller file once and checks its SHA-256 |
| `src/collect_wikipedia.py` | NYT number-one list pages by year; closed years frozen; `freeze()` |
| `src/collect_pageviews.py` | Monthly Wikipedia page views per article of the articles list |
| `src/collect_moves.py` | Old article names from "moved page" lines of each article's history |
| `src/collect_seattle.py` | Seattle library checkouts of King and Bachman, paged, with the data's update date |
| `src/collect.py` | CLI `python -m src.collect [--only ...]`; `run_all`, `main` |
| `tests/reference/articles.csv` | Wikipedia articles whose views are collected (`article`, `from`, `to` for old names, `wikidata_id`, `kind`) |
| `tests/reference/seattle_authors.csv` | Seattle creator spellings: `king`, `coauthor` (counts only for shared books), `excluded` namesakes |
| `docs/prepare.md` | Prepare contract: rules of the six sheet tables, problems (red) and candidates (letter) |
| `tests/reference/books.csv` | Approved book list: every book-like Wikidata record with a status (`book`, `cycle`, `omnibus`, `part`, `excluded`) and the reason |
| `tests/reference/adaptations.csv` | Approved releases with kind, relation to the book, foreign remake mark, manual book link, reason |
| `tests/reference/release_kinds.csv` | Wikidata kind label → release kind or `excluded`, with priority |
| `tests/reference/post45_books.csv` | Post45 title → book (incl. the 'ELL' typo, the two omnibus volumes) |
| `tests/reference/wikipedia_titles.csv` | Number-one rows without a known link → book (empty so far: every King row has a link) |
| `tests/reference/seattle_titles.csv` | Seattle title key → book, translation mark; empty book = not a book |
| `tests/fixtures/make_sample.py` | Builds the sample from the full collected answers; own copy of the title-key rule |
| `tests/fixtures/sample/` | The committed sample: real answers of 2026-11-11 for a few dozen items plus INVENTED rows |
| `tests/test_parse_wikipedia.py` | Contract tests for reading a number-one page (invented layouts and the six real pages) |
| `tests/test_prepare.py` | Contract tests for prepare on the sample; expected numbers recounted separately |
| `docs/refresh.md` | Weekly run contract: collect, prepare, compare, freeze last year, write, commit, the letter issue |
| `tests/fixtures/broken/` | Substituted inputs for the button: each folder overrides a few files of the sample |
| `tests/test_refresh.py` | Contract tests for the weekly run on copies of the sample with a fake writer |
| `README.md` | Public description: what is in it, the 2020/2021 border, sources and licences, definitions, roles |
| `LICENSE` | MIT, code only (data licences are in the README) |
| `src/parse_wikipedia.py` | Reads one year's number-one page into week rows (rowspan per column, `LayoutError`) |
| `src/prepare.py` | Loads files into DuckDB, runs `sql/*.sql` in the order of `SQL_ORDER`, writes the six CSVs; CLI `python -m src.prepare` |
| `docs/sql.md` | Each SQL file: what it reads, what it produces, in run order |
| `sql/init.sql` | Month helper and the empty `problems` / `candidates` tables |
| `sql/books_class.sql` | Fate of each record of the books answer (known, part, excluded, edition, candidate, noise) |
| `sql/release_labels.sql` | Kind labels of each adaptation record looked up in `release_kinds.csv` |
| `sql/releases_class.sql` | Release kind (smallest priority) and fate of each adaptation record |
| `sql/post45_weeks.sql` | King rows of Post45, their books, one row per book and week |
| `sql/wikipedia_match.sql` | King rows of the number-one pages and the book of each |
| `sql/bestseller_weeks.sql` | Sheet table `bestseller_weeks` |
| `sql/release_links.sql` | Book of each known release by the five link rules |
| `sql/release_scores.sql` | Latest Tomatometer and Metascore per release |
| `sql/adaptations.sql` | Sheet table `adaptations` |
| `sql/books.sql` | Sheet table `books` |
| `sql/views_monthly.sql` | Fate of each page-view month; kept months summed per item and month |
| `sql/seattle_class.sql` | Fate of each Seattle row and the book of its title |
| `sql/checkouts_monthly.sql` | Counted checkouts per book and month by kind of material |
| `sql/interest.sql` | Sheet table `interest` |
| `sql/candidates.sql` | Fills `candidates` for the weekly review issue |
| `sql/problems.sql` | Fills `problems` (red run reasons found in the tables) |
| `sql/cleaning_log.sql` | Sheet table `cleaning_log` |
| `sql/meta.sql` | Sheet table `meta` |
| `src/write.py` | Writes the six tables into a Google Sheet via hidden drafts and one atomic switch (shared with the author's other projects, byte-identical) |
| `docs/write.md` | Writer contract: drafts, check, switch, draft removal, unclear outcome, CLI |
| `tests/fake_sheets.py` | Fake Google Sheet with the writer's raw calls and injectable faults (shared with the author's other projects) |
| `tests/test_write.py` | Contract tests of the writer on the fake sheet, with this project's six tables |
| `checks/__init__.py` | Empty; makes `checks/` a package |
| `checks/sheet_live.py` | Live check of the writer on the real TEST sheet; report in `checks/sheet-live-report.txt` |
