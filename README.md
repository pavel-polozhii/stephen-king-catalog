# Stephen King: books and screen adaptations

A reference of every Stephen King book and every film and series made from them, built from open data. Pick a book, a range of years or a kind of adaptation and look: how many books
were adapted, which ones topped the New York Times list, how often a book was filmed again, what people
read and watch now.

Dashboard: [Stephen King: books and screen adaptations on Tableau Public](https://public.tableau.com/app/profile/test7526/viz/StephenKingCatalog/Dashboard1)

## What is in it

| Table | One row per | What it holds |
|---|---|---|
| `books` | book | year, kind (novel, novella, collection), signature (King, Richard Bachman, King with a co-author), weeks on the NYT list and at number one, number of adaptations |
| `adaptations` | film or series | year, kind, director, Rotten Tomatoes and Metacritic scores, the book it comes from (and the novella or story), first adaptation / remake / sequel / prequel, foreign remake |
| `bestseller_weeks` | book × week | rank and which list (see the border below) |
| `interest` | book or adaptation × month | Wikipedia page views; Seattle Public Library checkouts by format |
| `cleaning_log` | source × reason | what arrived, what was kept, what was dropped and why |
| `meta` | key | the date of every source and the run id |

## The 2020/2021 border

Up to 2020 the bestseller columns come from the full NYT **hardcover fiction** list (every rank, every
week). From 2021 they show **only the number-one weeks** of the NYT **combined print and e-book fiction**
list. The full list after 2020 is not openly available, and the NYT's own API terms forbid storing its
data, so the two periods are not the same measure: weeks in the list and best rank stay empty for books
published after 2020. The border is marked on the dashboard.

## Sources and licences

| Source | Used for | Licence and attribution |
|---|---|---|
| [Post45 Data Collective](https://data.post45.org/posts/nyt_hardcover_fiction_bestsellers/), "New York Times Hardcover Fiction Bestsellers, 1931–2020" (Jordan Pruett, 2022, doi [10.18737/CNJV1733p4520220211](https://doi.org/10.18737/CNJV1733p4520220211)) | bestseller weeks up to 2020 | CC BY 4.0 |
| Wikipedia, "List of The New York Times number-one books of 2021" … "of 2026" | number-one weeks from 2021 | CC BY-SA 4.0; the `bestseller_weeks` rows taken from Wikipedia are shared under the same licence |
| [Wikidata](https://www.wikidata.org/) | books, adaptations, directors, review scores, links between them | CC0 |
| [Wikimedia pageviews](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) | monthly article views since July 2015 | CC0 |
| [Seattle Public Library, Checkouts by Title](https://data.seattle.gov/Community-and-Culture/Checkouts-by-Title/tmmm-ytt6) | monthly checkouts since April 2005 | Public domain |

Data: Post45 Data Collective (CC BY 4.0), Wikipedia (CC BY-SA), Wikidata (CC0), Wikimedia pageviews,
Seattle Public Library.

## Definitions

- **Book** - something that came out as its own volume: a novel, a novella published on its own, or a
  collection. A novella printed only inside a collection belongs to that collection; a film made from
  it counts for the collection, and its card names the novella. Stories are not rows. Reprint omnibuses
  (The Bachman Books, the Dark Tower box set) are listed but not counted as books.
- **Adaptation** - a film, TV film, miniseries or series "based on" a King work in Wikidata. Shorts,
  seasons, episodes and pilots are left out. The first screen version of a book is an *adaptation*, a
  new version a *remake*; sequels and prequels are listed but not counted as adaptations of the book.
- **Link to a book** - only through Wikidata's "based on", never by title (two different films are
  called Carrie; "Mercy" is based on "Gramma"). A collection published after the film does not count.
- **Interest** - Wikipedia views of the article about the book or film (old article names are counted
  for the time the article lived under them) and checkouts in one public library, Seattle. Both are
  interest, not sales.

## What was dropped and why

Editions and translations; non-fiction, poems and comics; stories and novellas that never came out on
their own; box-office figures (recorded for few films and in different senses); IMDb, Goodreads, Google
Books and Amazon (their terms forbid storing or republishing). Every dropped row is counted in
`cleaning_log`.

## How it works

Python and SQL (DuckDB). Small collectors save every source's answer as it came; prepare turns them and
a set of hand-checked mapping tables (`tests/reference/`) into six tables, written to a Google Sheet that the Tableau Public dashboard reads. Closed years of the
Wikipedia lists are frozen in git. A weekly GitHub Actions run (collect, prepare, check the new tables
against the last ones, write, commit) is designed and has its contract and tests (`docs/refresh.md`), but
is not built yet; the tables are refreshed by hand.

This repository is a published snapshot of the working repository.

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m src.collect      # every source into raw/ and data/frozen/
.venv/bin/python -m src.prepare      # raw/ -> data/sheets/
.claude/check.sh                     # tests on the committed sample
```

## How this was built

I designed this analysis and ran it as a product: the requirements, the plan, the acceptance
rules and every decision are mine. The code was written by Claude, Anthropic's AI model,
working from that plan under rules I set: work moves on only when measured checks pass,
every fix comes with a test that would have caught it, and nothing ships until it passes
those checks, and no code ships until I have reviewed it myself. Claude is credited as co-author on every code commit.

## Licence

Code: MIT. Data: see the sources above.
