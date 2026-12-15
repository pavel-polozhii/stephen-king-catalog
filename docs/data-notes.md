# Data notes

Facts measured on the collected answers, 2026-11-11, by short one-off queries over `raw/` and `data/frozen/` (not by project code). Every number here is
"verified" in that sense unless marked "assumption".

## Post45 (`data/frozen/post45/nyt_full.tsv`)

- 60 386 rows, weeks 1931-10-12 … 2020-12-06; SHA-256 equals the pinned one.
- King rows: authors `Stephen King` 892, `Richard Bachman` 44, `Stephen King and Peter Straub` 38,
  `Stephen King and Owen King` 14, `Stephen King and Richard Chizmar` 3, `Step hen King` 1,
  `Stephen King.` 1. Together 993 rows, 906 distinct weeks, 162 rows at number one (141 before 2011,
  21 in 2011–2020) - as expected.
- 60 titles, 63 `title_id`s: `ELL` (2006-04-09, rank 10) is `CELL`; `CUJO`, `THE EYES OF THE DRAGON`,
  `LISEY'S STORY` have two `title_id`s each; `THE STAND` spans 1979–1991 (original and the 1990
  complete edition) under one `title_id`. So 59 books; `title_id` does not identify a book.
- Not King's own books: `THE BACHMAN BOOKS` (1985, omnibus), `THE DARK TOWER: Volumes 1-5` (2003, box
  set). `THE DARK TOWER` (2004) is volume 7.
- Same title, different word: `Barbara Kingsolver`, `Laurie R. King`, `Lily King` and others match
  "King" - the author list must be exact, not a pattern.

## Wikipedia number-one lists 2021–2026

- One generic reader works for all six pages: the first table after `==Fiction==`, rows split on `|-`,
  cells on a new line or `||`, an attribute part before `|` when it holds `rowspan`/`scope`/`align`,
  `rowspan` tracked per column. Five columns every year; headers differ (`Date, Book, Author` in 2021;
  `Issue date, Title, Author(s)` from 2022; reference header `{{Ref heading}}` from 2023).
- The week date of every row is in its reference link (`…/best-sellers/YYYY/MM/DD/combined-print-and-
  e-book-fiction/`): present in every row of every year. The date cell differs by year (`January 3`,
  `{{dts|January 2}}`), so the week comes from the link.
- Weeks per year: 2021 - 52, 2022 - 52, 2023 - 53, 2024 - 52, 2025 - 52, 2026 - 44 so far (last
  issue 2026-11-01, page revision 2026-10-25: issue dates run ahead of the edit date). One book per
  week, no week twice.
- King at number one: 2021 Billy Summers 08-22 and 08-29; 2022 Fairy Tale 09-25; 2023 Holly 09-24;
  2024 You Like It Darker 06-09; 2025 Never Flinch 06-15; 2026 none so far - the control weeks,
  all found.
- Titles without a link to their article: 23, 12, 16, 23, 28, 18 rows (2021…2026). Every King row has
  a link.
- Closed years 2021–2024 were frozen on the first collection; 2025 and 2026 are raw.

## Wikidata (`raw/wikidata/`)

- `books`: 762 rows; 290 are not editions or translations. With a form novel / novella / story or
  novella collection: 122 - novels 72 (70 dated), novellas 32 (29 dated), collections 18 (16 dated).
  Without any form: 31, among them `The Plant` (unfinished, serialized), `Faithful`, `Blood and
  Smoke` (audiobook), non-fiction (`On Writing`, `Danse Macabre`, `Guns`), poems and series records.
- Records with two forms: 9 (`Rita Hayworth and Shawshank Redemption` novel|novella,
  `Gwendy's Button Box` novel|novella, `You Like It Darker` story|novella collection, …). Without a
  date: 7 (`Secret Window, Secret Garden`, `If It Bleeds` the novella, `Nightmares and Dreamscapes`,
  …). Same label twice: `Everything's Eventual`, `Hearts in Atlantis`, `If It Bleeds` (collection and
  its title story).
- Bachman credit: recorded only on `Rage`; the signature comes from the book list.
- After 2020: Later, Billy Summers, Gwendy's Final Task, Fairy Tale, Holly, Never Flinch, Other Worlds
  Than These (2026-10-06); collections If It Bleeds (2020), You Like It Darker (2024); novellas inside
  them (Mr. Harrigan's Phone, Rattlesnakes, The Answer Man, The Dreamers) - as expected.
- `adaptations`: 129 rows; by kind: film 69, miniseries 14, series 9, TV film 6 = 98 releases; the
  rest are shorts 5, film series 4, episodes 2, seasons 2, pilot 1, stage, games, characters.
- Two of the 98 are short films recorded as `film`: The Woman in the Room (1983, 30 minutes) and Battle
  (1986, 10 minutes) by their running time (P2047). An independent check against Wikipedia (2026-11-11)
  found three more: Night Surf (2002) and Graduation Afternoon (2020) are Dollar Baby shorts, Jordan
  Hates the Writing (2017) a web-series parody. The approved list excludes all five: 93 releases.
- Wikidata misses most sequels outside "based on" (Pet Sematary Two, A Return to Salem's Lot, Children
  of the Corn V…): by the project's rule they are not linked and not listed.
- Link of the 98 releases to the 122 candidate books (through "based on", or the collection the
  source is part of, when the collection is not newer than the release): 67 directly, 27 through a
  collection, 4 without a book - `Creepshow` (stories `The Crate`, `Weeds`), `The Dark Tower` 2017
  (the cycle), `Jordan Hates the Writing` (no source). 53 distinct books get a release. Later `The Dark Tower`
  2017 was linked to the cycle by hand (`book_override` in `tests/reference/adaptations.csv`).
- Sources with several releases (candidates for `remake` / `sequel` / `prequel`): Carrie
  (1976, The Rage: Carrie 2 1999, 2002, 2013, a 2026 miniseries), 'Salem's Lot (1979, 2004, 2024), It
  (1990, Woh 1998, 2017, It: Chapter Two 2019, It: Welcome to Derry 2025), Pet Sematary (1989, 2019,
  Bloodlines 2023), Children of the Corn (1984, IV 1996, 2009, 2020), The Mangler (1995, Reborn 2005),
  Firestarter, The Running Man, The Shining, The Stand, The Dead Zone, The Mist, Misery (Julie
  Ganapathi 2003), Quitters, Inc. (Cat's Eye 1985, No Smoking 2007), Trucks. Most sequels of Children of
  the Corn have no "based on" in Wikidata and do not appear at all.
- Newest releases: The Life of Chuck (2024-09), Salem's Lot (2024-09), The Monkey (2025-02), The
  Institute (series, 2025-07), The Long Walk (2025-08), It: Welcome to Derry (2025-10), The Running Man
  (2025-11), Carrie (miniseries, 2026-10).
- Novellas recorded inside a collection that releases are based on: The Body, Apt Pupil, Rita
  Hayworth… (Different Seasons), The Langoliers, Secret Window… (Four Past Midnight), 1922, Big
  Driver, A Good Marriage (Full Dark, No Stars), Low Men in Yellow Coats (Hearts in Atlantis), Riding
  the Bullet (Everything's Eventual), Mr. Harrigan's Phone (If It Bleeds), The Mist (Skeleton Crew).

## Seattle (`raw/seattle/`)

- 44 075 grouped rows; last update of the data set 2026-09-06 (`rowsUpdatedAt`); last month 2026-08.
- Creators returned: `Stephen King` 26 566 rows, `King, Stephen, 1947-` 16 223, `King, Stephen
  Michael` 531 (namesake), `Bachman, Richard` 370, `Richard Bachman` 137, `Chizmar, Richard, 1965-`
  122, `King, Stephen D., 1963-` 48 (namesake), `King, Stephen.` 41, `Chizmar, Richard T.` 37. No
  unknown King spelling.
- Kinds: `AUDIOBOOK` 13 616, `BOOK` 13 106, `EBOOK` 12 534, `SOUNDDISC` 4 149, `Audiobook` 299,
  `Ebook` 254, `SOUNDREC` 56, `LARGEPRINT` 52, `REGPRINT` 9 - case differs, as expected.
- 767 distinct titles. Books after 2020 appear under 4–6 spellings each (`Holly`, `Holly
  (unabridged)`, `Holly:  (unabridged)` with two spaces, `Holly : a novel / Stephen King.`, a Spanish
  translation). `Other Worlds Than These` (2026-10) is not there yet.
- Update history: the data set's metadata says only "Refresh Frequency: Monthly"; the Internet Archive
  has three copies of it, all of 2025-02-12. A history of updates is not available from outside, so
  the threshold of the freshness mark is an assumption (45 days after `rowsUpdatedAt`, in
  `config/settings.yaml`); on 2026-11-11 the last update is 66 days old. Every weekly run records
  `rowsUpdatedAt` in `meta`, so a real history accumulates in git.

## Pageviews (`raw/pageviews/`)

- 250 articles collected, none unknown to the service. Monthly answers include the current, partial
  month (2026-11 on 2026-11-11).
- An old article name keeps its own counter after a rename: `Christine (novel)` has views from
  2015-07 to 2026-11 (28 in 2026-11, now a redirect to another page) - old names count only for the
  time the article lived under them.
