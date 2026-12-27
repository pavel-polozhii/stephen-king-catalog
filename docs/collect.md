# Collect

## Purpose

One small collector per source saves the source's answer as it came (no parsing, no selection) so that
prepare and the checks work on the same bytes. A refusal, a rate limit or a broken answer is retried
and then an error - never "nothing new".

## Location

- `src/settings.py` - `load(path=None) -> dict` (copied from `nyc-rideshare-analysis`).
- `src/fetch.py` - shared requests: signature, retries, pauses.
- `src/common.py` - shared by the collectors: config paths, `.part` + rename writes, the article key,
  reading the articles CSV.
- `src/collect_wikidata.py`, `src/collect_post45.py`, `src/collect_wikipedia.py`,
  `src/collect_pageviews.py`, `src/collect_moves.py`, `src/collect_seattle.py` - one per source.
- `src/collect.py` - CLI that runs them: `python -m src.collect [--only NAME[,NAME…]]`.
- `queries/*.rq` - the Wikidata queries (written and checked live, 2026-11-11).
- Standard library only (`urllib.request`), as in rides: the tests' network guard covers it.

## Shared rules (`src/fetch.py`)

| Name | Signature | What it does |
|---|---|---|
| `FetchError` | exception | Every failure below; the collectors let it through, the CLI prints it and exits 1. |
| `Answer` | dataclass: `status: int`, `body: bytes`, `headers: dict` (names lower-cased) | One finished answer. |
| `get` | `get(url, cfg, params=None, headers=None, allow_404=False, sleep=time.sleep) -> Answer` | One GET with `User-Agent: cfg.source.user_agent` (always; extra `headers` are added, never replace it) and timeout `http.timeout_s`. `200` → the answer. `404` → the answer if `allow_404`, else `FetchError`. `403`, `429`, any `5xx`, a timeout, a refused or dropped connection, a body shorter than its `Content-Length` → **retry**: wait, then the same request again, at most `http.retries` extra attempts, then `FetchError` naming the URL and the last problem. The wait is the answer's `Retry-After` in seconds when it has one (capped at `http.max_retry_after_s`), else `http.retry_pause_s`. Any other status (e.g. `400`) → `FetchError` at once, no retry. |
| `get_json` | `get_json(url, cfg, params=None, headers=None, allow_404=False, sleep=time.sleep)` | `get` and parse the body as JSON. A `200` whose body is not JSON counts as a broken answer and is retried by the same rule (the Wikidata service answers a timed-out query with a `200` text page). Returns `None` for an allowed `404`. |

Pauses between requests of one collector are that collector's `pause_s`, taken with the injected
`sleep` between two requests, never before the first one. Every collector takes `sleep` and passes it
down to `get`, so tests never wait.

Every file a collector writes is written to `<name>.part` first and renamed when complete, so a crash
never leaves half a file under the real name. Folders are created when missing. Paths in `cfg` are
relative to the repo root (`settings.REPO_ROOT`), unless absolute.

## Collectors

Every collector is `run(cfg, today=None, sleep=time.sleep) -> dict`; `today` is a `datetime.date`
(default: today). The returned dict is the summary shown below.

### Wikidata - `collect_wikidata.run`

- Runs every `*.rq` file of `wikidata.queries_dir`, in sorted file-name order, `wikidata.pause_s`
  between queries. Request: GET `wikidata.endpoint` with params `query=<file text>`, `format=json`,
  header `Accept: application/sparql-results+json`.
- Saves the parsed answer unchanged as `<raw_dir>/<query name>.json` (name = file name without `.rq`),
  and `<query name>.meta.json` = `{"query": "<name>", "fetched_at": "<ISO UTC>", "rows": <bindings>}`.
- An answer without `results.bindings`, or with zero bindings → `FetchError` (an empty Wikidata answer
  is a red run of the weekly refresh), and the earlier file of that query is left as it was.
- Summary: `{"queries": {"<name>": <rows>, …}}`.

### Post45 - `collect_post45.run`

- Source closed in 2020: fetched once. `post45.dest` exists and its SHA-256 equals `post45.sha256` →
  no request at all, summary `{"post45": "present"}`.
- `dest` exists with another checksum → `FetchError` (someone changed a frozen file), no request.
- Otherwise GET `post45.url`; the body's SHA-256 must equal `post45.sha256`, else `FetchError` and
  nothing is written. Writes `dest` and `dest + ".meta.json"` = `{"url", "sha256", "size",
  "fetched_at"}`. Summary `{"post45": "downloaded"}`.

### Wikipedia number-one lists - `collect_wikipedia.run`

- Years `wikipedia.first_year` … `today.year`. Title = `wikipedia.page_title` with the year.
- A year whose `<frozen_dir>/<year>.json` exists → not fetched (`"frozen"`).
- Request per year: GET `wikipedia.api` with params `action=query`, `prop=revisions`,
  `rvprop=ids|timestamp|content`, `rvslots=main`, `titles=<title>`, `format=json`, `formatversion=2`;
  `wikipedia.pause_s` between years.
- The page exists → file `{"year", "title", "pageid", "revid", "timestamp", "fetched_at", "wikitext"}`
  (`timestamp` = the revision's, `wikitext` = `revisions[0].slots.main.content`).
  - year ≤ `today.year - 2` (a closed year never fetched before) → written to `<frozen_dir>/<year>.json`
    (`"frozen_now"`), and an older `<raw_dir>/<year>.json` of that year is removed (one copy only);
  - last year and the current year → `<raw_dir>/<year>.json` (`"fetched"`).
- The page is missing (`"missing": true`):
  - current year → nothing written, any old `<raw_dir>/<year>.json` removed (`"missing"`) - prepare
    reads this as "nothing new yet";
  - any earlier year → `FetchError` (a closed year must exist).
- `freeze(year, cfg)`: moves `<raw_dir>/<year>.json` to `<frozen_dir>/<year>.json`. Refuses with
  `FetchError` when the frozen file already exists or the raw one is missing. **Whether** to freeze is
  the weekly run's decision (first green run after 1 March, 52–53 weeks), not this
  module's.
- Summary: `{"years": {"2021": "frozen" | "frozen_now" | "fetched" | "missing", …}}`.

### Pageviews - `collect_pageviews.run`

- Articles = the distinct values of column `article` of the CSV `pageviews.articles` (header row;
  other columns are for prepare). Empty file or no `article` column → `FetchError`.
- Per article: GET `pageviews.url` with `article` = the title with spaces as `_`, then percent-encoded
  with nothing kept safe (`/`, `?`, `&`, `'` encoded), `start` = `pageviews.first_day` as `YYYYMMDD00`,
  `end` = `today` as `YYYYMMDD00`. `allow_404=True`: the service answers `404` for an article without
  data. `pageviews.pause_s` between articles.
- File `<raw_dir>/<key>.json` where `key` = first 16 hex characters of SHA-1 of the article title as
  given in the CSV (UTF-8): `{"article", "fetched_at", "not_found": bool, "items": [["YYYY-MM", views],
  …]}` - `items` from the answer's `items` (`timestamp` `YYYYMMDD00` → `YYYY-MM`), in answer order; for
  a `404`, `not_found: true` and `items: []`.
- Summary: `{"articles": <count>, "not_found": <count>}`.

### Article moves - `collect_moves.run`

- Articles = the same CSV, but only rows whose column `to` is empty (the current names).
- Per article: GET `wikipedia.api` with `action=query`, `prop=revisions`, `rvprop=timestamp|comment`,
  `rvlimit=max`, `titles=<article>`, `format=json`, `formatversion=2`; while the answer has `continue`,
  repeat with every key of `continue` added to the params. `moves.pause_s` between all requests.
- Keeps only revisions whose `comment` matches `moves.comment_pattern` (regex search). File
  `<raw_dir>/<key>.json` (same key rule) = `{"article", "fetched_at", "moves": [{"timestamp", "old",
  "new"}, …]}`, newest first as the API gives them. A missing page → `FetchError`.
- Not part of the weekly run: run when the article list is built or a rename is suspected.
- Summary: `{"articles": <count>, "moves": <count>}`.

### Seattle checkouts - `collect_seattle.run`

- GET `seattle.meta` → saved unchanged as `<raw_dir>/meta.json` (it carries `rowsUpdatedAt`, the date
  the data was last updated).
- Creators: every `creator` of the CSV `seattle.authors` whose `status` is `coauthor` (exact spelling).
- Query, paged: GET `seattle.resource` with
  - `$select` = the `group_by` columns, then `sum(checkouts) as checkouts`;
  - `$where` = `upper(creator) like '<PREFIX>%'` for each `creator_prefixes` entry, and
    `creator = '<spelling>'` for each co-author spelling, joined by ` or `; single quotes inside a value
    doubled;
  - `$group` = the `group_by` columns joined by `,`; `$order` = the same; `$limit` = `page_size`;
    `$offset` = 0, `page_size`, 2 × `page_size`, … until a page has fewer than `page_size` rows;
    `seattle.pause_s` between requests.
- File `<raw_dir>/checkouts.json` = `{"fetched_at", "rows_updated_at": <meta rowsUpdatedAt>, "rows":
  [<every row of every page, in order>]}`. Zero rows → `FetchError`.
- Summary: `{"rows": <count>, "pages": <count>, "rows_updated_at": <int>}`.

## CLI

`src/collect.py` has `run_all(names, cfg, today=None, sleep=time.sleep) -> list[tuple[str, dict]]`
(runs the named collectors in the order below, returns `(name, summary)` pairs; an optional
`report(name, summary)` is called after each one, so `main` prints a line before a later failure; it calls
`collect_<name>.run` through the module attribute, so a test can replace one) and `main(argv=None) ->
int`. `python -m src.collect` runs, in this order: post45, wikidata, wikipedia, pageviews, seattle (moves only
when named in `--only`). `--only` takes names from `post45, wikidata, wikipedia, pageviews, moves,
seattle`. Prints one line per collector with its summary as JSON. A `FetchError` → message on stderr,
exit 1, the later collectors are not run.

## Examples

```bash
.venv/bin/python -m src.collect
.venv/bin/python -m src.collect --only wikipedia,seattle
.venv/bin/python -m src.collect --only moves
```

## Dependencies

`config/settings.yaml` (`source`, `http`, `wikidata`, `post45`, `wikipedia`, `pageviews`, `moves`,
`seattle`); `queries/*.rq`; `tests/reference/articles.csv` and `tests/reference/seattle_authors.csv`
(written by hand and checked against the sources).

## Links

Prepare reads `raw/` and `data/frozen/`. The weekly run (a design only, not built) calls the collectors
and decides freezing. Retry approach (wait, retry, then error; a refusal is never "nothing new") follows
`nyc-rideshare-analysis/src/download.py` (`_with_retries`, `_request`); the code differs because these
are API answers, not resumable files.
