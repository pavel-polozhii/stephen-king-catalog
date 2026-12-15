# SQL

Run by `src/prepare.py` in the order below, one connection, nothing is persisted. Parameters are small
tables loaded from `cfg` (`params`, `king_ids`, `post45_authors`, `candidate_forms`, `edition_kinds`, …) and the
reference files (`ref_*`); raw tables are `wd_*`, `post45_rows`, `wikipedia_rows`, `pageview_rows`, `seattle_rows`.

| File | Reads | Produces |
|---|---|---|
| `init.sql` | - | macro `month_index`, empty `problems`, `candidates` |
| `books_class.sql` | `wd_books`, `ref_books`, kind and form lists | `wd_books_class` (fate per answer record) |
| `release_labels.sql` | `wd_adaptations`, `ref_release_kinds` | `wd_adaptation_labels` (one row per kind label) |
| `releases_class.sql` | `wd_adaptation_labels`, `wd_adaptations`, `ref_adaptations` | `wd_adaptations_class` (kind, fate) |
| `post45_weeks.sql` | `post45_rows`, `post45_authors`, `ref_post45_books` | `post45_king`, `post45_weeks` |
| `wikipedia_match.sql` | `wikipedia_rows`, `ref_books`, `ref_articles`, `ref_wikipedia_titles` | `wikipedia_king` (book or NULL) |
| `bestseller_weeks.sql` | `post45_weeks`, `wikipedia_king`, `ref_books` | sheet `bestseller_weeks` |
| `release_links.sql` | `ref_adaptations`, `ref_books`, `wd_sources`, `king_ids` | `release_links` (book, source, via collection) |
| `release_scores.sql` | `wd_scores`, `params` | `release_scores` |
| `adaptations.sql` | `ref_adaptations`, `release_links`, `release_scores`, `wd_adaptations` | sheet `adaptations` |
| `books.sql` (incl. `card_note`) | `ref_books`, `sheet_bestseller_weeks`, `release_links`, `counted_relations` | sheet `books` |
| `views_monthly.sql` | `pageview_rows`, `ref_books`, `ref_adaptations`, `params` | `interest_items`, `pageview_class`, `views_monthly` |
| `seattle_class.sql` | `seattle_rows`, `ref_seattle_*`, `ref_books` | `seattle_class` (fate per row) |
| `checkouts_monthly.sql` | `seattle_class`, `material_kinds` | `checkouts_monthly` |
| `interest.sql` | `views_monthly`, `checkouts_monthly`, `seattle_rows` | sheet `interest` |
| `candidates.sql` | the class tables, `wikipedia_king`, `seattle_*`, `sheet_interest` | rows in `candidates` |
| `problems.sql` | reference and raw tables, `wikipedia_*`, `post45_king` | rows in `problems` |
| `cleaning_log.sql` | the class tables and raw tables (also counts `week_link_differs` from `wikipedia_rows.link_week`) | sheet `cleaning_log` |
| `meta.sql` | raw tables, `views_monthly`, `candidates`, `run_info` | sheet `meta` |
