# Refresh (the weekly scheduled run)

**Status: a design only, not built.** The catalog changes too rarely for a weekly run, so the tables are updated
by hand. `src/refresh.py` and the workflow do not exist, and their tests are skipped.

## Purpose

Once a week on GitHub (and by a button): collect the current sources, prepare the six tables, check
them against the last committed ones, write them to the Google Sheet, commit them, and put new things
(candidates) into one GitHub issue, the weekly review issue. A broken source or a failed check → nothing
is written or committed, the run is red (GitHub e-mails the maintainer). A late source is not red: its date
is on the dashboard and the review issue says so.

## Location

- `src/refresh.py` - `run(cfg, today, now, *, target, write_enabled, live_write, broken=None, deps=None)
  -> Result`; CLI `python -m src.refresh [--target test|live] [--broken NAME]`.
- `.github/workflows/refresh.yml` - the schedule and the button (frame copied from
  `nyc-rideshare-analysis`; the job's work is new).
- `tests/fixtures/broken/<NAME>/` - substituted inputs for the button (below).

## API

| Name | What it does |
|---|---|
| `RefreshError` | Every red outcome; the CLI prints it and exits 1. |
| `Result` | dataclass: `state` (`"dry_run"`, `"written"`), `target`, `message`, `letter` (list of str), `frozen` (list of years frozen by this run). |
| `stale(day, today, max_days) -> str or None` | `None` when `today − day ≤ max_days`; else one line with both dates and the age. Adapted from rides' `stale()` (which counts from a month's end). |
| `compare(before, now) -> list[str]` | Problems of the new `books` table against the committed one (`before` = rows of `data/sheets/books.csv` as dicts, or `None`): every `wikidata_id` of `before` is still a row; for each, `weeks_no1_n` did not decrease. `before is None` → no problems (first run). |
| `letter_lines(candidates, notes) -> list[str]` | One line per candidate, grouped by `kind` in the order `book, release, release_kind, no1_book, rename, seattle_author, seattle_title`, then the freshness notes; `- <kind>: <key> - <detail>`. |
| `run(...)` | The steps below. `deps` replaces the outside world in tests: `collect` (default `src.collect.run_all`), `prepare` (`src.prepare.run`), `freeze` (`src.collect_wikipedia.freeze`), `read_tables`, `open_book`, `write` (`src.write`), each called with the arguments named in the steps. |

## Steps of `run`

1. **Inputs.** `broken` given → a temporary copy of the sample `tests/fixtures/sample/` with the files
   of `tests/fixtures/broken/<broken>/` laid over it (same layout: `raw/…`, `frozen/…`, `reference/…`;
   a broken folder holds only the files it changes), and the paths of `cfg` pointed at that copy for
   this run only; nothing is collected. An unknown name → `RefreshError`. A `broken` run may only target `test`
   (`RefreshError` before any work otherwise). Without `broken`: `collect(["post45", "wikidata",
   "wikipedia", "pageviews", "seattle"], cfg, today)`; a `FetchError` → `RefreshError`.
2. **Prepare.** `prepare(cfg, today, run_id, now)` with `run_id` = `now` as `YYYYMMDDTHHMMSSZ`. Any
   problem → `RefreshError` listing them (nothing written).
3. **Against the last run.** `compare(before, books)`; `before` from `prepare.sheets_dir/books.csv`
   when it exists (in a `broken` run: `sheets/books.csv` of the copy, when present). Any
   problem → `RefreshError`. No file → the letter gets `first run: nothing to compare with`.
4. **Freezing last year** (not in a `broken` run). Last year = `today.year − 1`. When
   `<frozen_dir>/<last year>.json` is missing and `today` is on or after 1 March: the number of rows
   `parse_wikipedia.weeks` reads from the raw page of last year is in `closed_year_weeks` →
   `freeze(last year)`, recorded in `Result.frozen`; otherwise, on or after
   1 April → `RefreshError` (`"<year> still has N weeks, cannot freeze"`); before 1 April → the letter
   line `"<year> has N weeks, waiting before freezing"`. A dry run freezes too (the move is in the
   working copy; only a written live run commits it, and an uncommitted freeze simply happens again
   next week).
5. **Freshness notes (green).** `stale(meta.wikipedia_last_week, today, checks.wikipedia_stale_days)`;
   no page of `today.year` after 31 January (`meta.wikipedia_revision` is of an earlier year's page) →
   `no Wikipedia page for <year> yet`; `stale(meta.seattle_updated_at, today, prepare.seattle_stale_days)`.
   Each note becomes a letter line; none is red.
6. **Keep.** Not `broken` → the six CSVs replace `prepare.sheets_dir` (`prepare.write_tables`). A
   `broken` run writes them into a temporary folder; the repository does not change.
7. **Write.** `write_enabled` false → `Result("dry_run")`. True: `target` = `test` → write the test
   sheet; `target` = `live` → write the live sheet only when `live_write` is true, else
   `Result("dry_run")` with the message `live write is off`. Any exception from `read_tables`,
   `open_book` or `write` → `RefreshError` naming it (the writer's own `WriteError` included; the
   module imports the writer only inside the default functions, so it loads without `src/write.py`). Writer:
   `open_book(cfg, target)` then `write(book, tables, cfg, run_id)` with `tables` read from the folder of
   step 6 (`read_tables`).
8. **Letter.** `Result.letter` = `letter_lines(candidates, notes)`. When the environment variable
   `LETTER_FILE` is set and the letter is not empty, the CLI writes the lines there.

`deps` missing keys are taken from the module's `DEFAULT_DEPS` dict (the real functions).
The CLI: `today`/`now` from `utc_now()` (a module function, so tests can fix the clock); `write_enabled` = the key file exists (`GOOGLE_KEY_FILE`, as
`open_book` finds it); `live_write` = env `LIVE_WRITE` is `on`. It prints the message, every letter
line, and as its last line `refresh-result state=<state> target=<target> frozen=<years, comma-separated
or empty>`.

## The workflow (`.github/workflows/refresh.yml`)

- Triggers: `schedule` once a week - **Saturday 06:41 UTC** (the rides project runs on Wednesday;
  one Google service account, one quota) - and `workflow_dispatch` with inputs `target` (`test` default,
  `live`) and `broken` (choice: empty or a folder name of `tests/fixtures/broken/`). The schedule uses
  `live`.
- `concurrency: { group: refresh, cancel-in-progress: false }`; `permissions: contents: write,
  issues: write`.
- Steps: checkout → Python 3.13 with pip cache → `pip install -r requirements.txt` → the key from secret
  `GOOGLE_SHEETS_KEY` into `$RUNNER_TEMP/key.json` only when the secret is set, export
  `GOOGLE_KEY_FILE` → `python -m src.refresh` with `--target`, `--broken`, env `LIVE_WRITE` from the
  repository variable, `SHEET_ID_TEST`/`SHEET_ID_LIVE` from repository variables, `LETTER_FILE` =
  `$RUNNER_TEMP/letter.md` → last line to step outputs.
- **Commit** only when `state == written`, target `live` and no `broken`: `git add data/sheets
  data/frozen`; nothing staged → no commit; as `github-actions[bot]` with message `Data: weekly refresh
  <run date>`; a rejected push → fetch, rebase, push once more.
- **Letter:** when `$RUNNER_TEMP/letter.md` exists: the open issue with label `candidates` (`gh issue
  list --label candidates --state open --limit 1`) gets the file as its new body (`gh issue edit`);
  none open → `gh issue create --label candidates --title "Weekly run: new things to review"`. One
  open issue at a time, no duplicate every week. A `broken` run never touches the issue.
- Key in secrets, live write off (`LIVE_WRITE` unset): the button can write the test sheet; the
  schedule builds and checks, writes nothing, commits nothing. `LIVE_WRITE` = `on` only after explicit
  approval.

## Broken inputs for the button (`tests/fixtures/broken/`)

Each folder holds only the files that differ from the sample, so exactly one check fails:
- `empty_wikidata` - `books.json` with zero rows → red;
- `unknown_layout` - the 2026 page without its Fiction table → red;
- `old_seattle` - `rowsUpdatedAt` 200 days before the run → **green**, a letter line.

## Settings

`checks.wikipedia_stale_days`, `prepare.seattle_stale_days`, `prepare.closed_year_weeks`, plus
everything the called modules use.

## Links

Uses `src.collect`, `src.prepare`, `src.parse_wikipedia`, `src.collect_wikipedia.freeze`, `src.write`.
The signals file and `gh issue` follow the approach of the author's other analysis project, with one
change: one open issue is updated, not a new one each week.
