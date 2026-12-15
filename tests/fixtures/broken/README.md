# Broken inputs for the weekly run's button

Each folder holds only the files that differ from `tests/fixtures/sample/`; the run lays them over a
copy of the sample (docs/refresh.md). Exactly one thing is broken in each:

- `empty_wikidata/raw/wikidata/books.json` - zero rows (red);
- `unknown_layout/raw/wikipedia/2026.json` - the Fiction section renamed, so no table is found (red);
- `old_seattle/raw/seattle/` - data set last updated 2025-01-01 (green, a letter line).
