-- Sheet table books: one row per known book, cycle and omnibus, with bestseller and adaptation counts.
CREATE TABLE sheet_books AS
WITH hardcover AS (
    SELECT book_id, count(DISTINCT week) AS weeks_listed_n, min(rank_n) AS best_rank_n
    FROM sheet_bestseller_weeks WHERE "list" = 'hardcover' GROUP BY book_id
), no1 AS (
    SELECT book_id, count(DISTINCT week) AS weeks_no1_n, min(week) AS first_no1_week
    FROM sheet_bestseller_weeks WHERE rank_n = 1 GROUP BY book_id
), adapted AS (
    SELECT l.book_id, count(*) AS adaptations_n, min(r.year) AS first_adaptation_year_n
    FROM release_links l JOIN ref_adaptations r ON r.wikidata_id = l.id
    WHERE l.book_id IS NOT NULL AND r.relation IN (SELECT relation FROM counted_relations)
    GROUP BY l.book_id
)
SELECT b.wikidata_id, b.title, b.year, b.kind, b.signature,
       CASE WHEN b.status = 'book' THEN 'yes' ELSE 'no' END AS counts_as_book,
       CASE WHEN b.year > p.post45_last_year THEN NULL ELSE coalesce(h.weeks_listed_n, 0) END AS weeks_listed_n,
       CASE WHEN b.year > p.post45_last_year THEN NULL ELSE h.best_rank_n END AS best_rank_n,
       coalesce(n.weeks_no1_n, 0) AS weeks_no1_n, n.first_no1_week,
       coalesce(a.adaptations_n, 0) AS adaptations_n, a.first_adaptation_year_n, b.enwiki, b.card_note
FROM ref_books b CROSS JOIN params p
LEFT JOIN hardcover h ON h.book_id = b.wikidata_id
LEFT JOIN no1 n ON n.book_id = b.wikidata_id
LEFT JOIN adapted a ON a.book_id = b.wikidata_id
WHERE b.status IN ('book', 'cycle', 'omnibus')
ORDER BY b.year, b.title, b.wikidata_id;
