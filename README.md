# Stephen King: books and screen adaptations

A catalog of Stephen King's fiction books and their screen adaptations, built from open data. On the
dashboard, filter by book, year or type of adaptation. It shows:

- how many books were adapted
- which ones topped the New York Times bestseller list
- how often a book was filmed again
- how much interest the books and films draw now

**Dashboard:** [Stephen King: books and screen adaptations on Tableau Public](https://public.tableau.com/app/profile/test7526/viz/StephenKingCatalog/Dashboard1)

## What is in it

| Table | One row per | What it holds |
|---|---|---|
| `books` | book | year, kind (novel, novella, collection; cycles and reprint omnibuses are listed too), byline (`signature`: King, Bachman, King with a co-author), weeks on the NYT list, best rank and weeks at number one, number of adaptations |
| `adaptations` | film or series | year, kind, director, Rotten Tomatoes and Metacritic scores, the book it comes from (and the novella or story, if any), relation to the source (adaptation / remake / sequel / prequel), whether it is a foreign remake |
| `bestseller_weeks` | book × week | rank and which list (see the 2020/2021 break below) |
| `interest` | book or adaptation × month | Wikipedia page views; Seattle Public Library checkouts by format |
| `cleaning_log` | source × reason | what arrived, what was kept, what was dropped and why |
| `meta` | key | the date of every source and the run ID |

## The 2020/2021 break

Through 2020, the bestseller columns come from the full NYT **hardcover fiction** list (every rank, every
week). From 2021, they show **only the number-one weeks** of the NYT **combined print and e-book fiction**
list. The full list after 2020 is not openly available, and the NYT's own API terms forbid storing its
data. So the two periods do not measure the same thing. Weeks on the list and best rank are empty for
books published after 2020. The break is marked on the dashboard.

## Sources and licenses

| Source | Used for | License and attribution |
|---|---|---|
| [Post45 Data Collective](https://data.post45.org/posts/nyt_hardcover_fiction_bestsellers/), "New York Times Hardcover Fiction Bestsellers, 1931–2020" (Jordan Pruett, 2022, doi [10.18737/CNJV1733p4520220211](https://doi.org/10.18737/CNJV1733p4520220211)) | bestseller weeks up to 2020 | CC BY 4.0 |
| Wikipedia, "List of The New York Times number-one books of 2021" … "of 2026" | number-one weeks from 2021 | CC BY-SA 4.0; the `bestseller_weeks` rows taken from Wikipedia are shared under the same license |
| [Wikidata](https://www.wikidata.org/) | books, adaptations, directors, review scores, links between them | CC0 |
| [Wikimedia pageviews](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) | monthly article views since July 2015 | CC0 |
| [Seattle Public Library, Checkouts by Title](https://data.seattle.gov/Community-and-Culture/Checkouts-by-Title/tmmm-ytt6) | monthly checkouts since April 2005 | Public domain |

Attribution: Post45 Data Collective (CC BY 4.0), Wikipedia (CC BY-SA 4.0), Wikidata (CC0), Wikimedia pageviews (CC0),
Seattle Public Library (public domain).

## Definitions

- **Book** - a work published as its own volume: a novel, a stand-alone novella or a collection. A novella printed only inside a collection belongs to that collection. A film based on
  such a novella counts toward the collection, and the film's row names the novella. Short stories do not
  get their own rows. Cycles (such as *The Dark Tower*) and reprint omnibuses (such as *The Bachman Books*) are listed
  but not counted as books.
- **Adaptation** - a film, TV film, miniseries or series "based on" a King work in Wikidata. Shorts,
  seasons, episodes and pilots are left out. The first screen version of a novel, novella or story is
  marked *adaptation*. A later version of the same work is marked *remake*. *It: Chapter Two*, the
  second part of the 2017 film *It*, is marked *adaptation*, not *remake*. Sequels and prequels are listed but not counted as
  adaptations of the book.
- **Film-to-book link** - only through Wikidata's "based on", never by title. Titles can
  repeat: four screen versions are called *Carrie*. A film title can also differ from its source:
  *Mercy* is based on "Gramma". A collection published after the film does not count as the film's source.
- **Interest** - Wikipedia views of the article about the book or film, plus checkouts from a single
  library, the Seattle Public Library. Views under an old article title count for the period when the
  article had that title. Both measure interest, not sales.

## What was dropped and why

From the collected data:

- Edition and translation records in Wikidata.
- Nonfiction, poems and comics.
- Stories and novellas that never came out on their own.

Every row dropped from the collected data is counted in `cleaning_log`. Not collected at all:

- Box-office figures: recorded for only a few films and defined inconsistently.
- Google Books and Amazon: their terms forbid storing their data.
- IMDb: its terms forbid republishing its data.
- Goodreads: no longer gives access to its data.

## How it works

Python 3.13, SQL and DuckDB. The `collect` step saves the raw data from each source exactly as received.
The `prepare` step turns this data and a set of hand-checked mapping tables (`tests/reference/`) into six
tables. The tables are written to a Google Sheet that feeds the Tableau Public dashboard. Wikipedia lists
for 2021-2024 are frozen in Git.

A weekly GitHub Actions workflow is designed but not built yet. Its specification and tests are already written
(`docs/refresh.md`); the tests are skipped until the workflow exists. The workflow will run the `collect` and `prepare`
steps. It will then check that no book has disappeared since the previous run. Finally, it will write the
tables to the sheet and commit the changes. For now, collecting, preparing and writing to the sheet are done by hand. The current tables were built on 2026-11-12 from data collected on 2026-11-11.

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m src.collect      # every source into raw/ and data/frozen/
.venv/bin/python -m src.prepare      # raw/, data/frozen/, tests/reference/ -> data/sheets/
.venv/bin/python -m src.write --target test   # data/sheets/ -> a Google Sheet (needs a service-account key and the sheet ID in SHEET_ID_TEST)
.claude/check.sh                     # tests on the committed sample
```

This repository is a published snapshot of a separate private working repository.

## How this was built

I designed this project and ran it as a product. The requirements, the plan, the acceptance rules and
every decision are mine. The code was written by Claude, Anthropic's AI model, working from that plan.
I also set the rules Claude works by. Work moves on only when it passes measurable checks. Every fix comes
with a test that would have caught the bug. Nothing ships until it passes those checks and I have
reviewed it myself. Claude is credited as co-author on every code commit.

## License

Code: MIT (`LICENSE`). Data: see Sources and licenses above.
