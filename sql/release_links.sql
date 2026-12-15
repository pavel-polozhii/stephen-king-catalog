-- The book of each known release by the five rules of docs/prepare.md (first rule that gives one wins;
-- inside a rule the earliest book year, then the smaller id).
CREATE TABLE release_links AS
WITH rel AS (
    SELECT wikidata_id AS id, year, book_override FROM ref_adaptations WHERE status = 'release'
), src AS (
    SELECT DISTINCT work, src, src_label, src_author, parent, parent_year FROM wd_sources
), hits AS (
    SELECT r.id, 1 AS rule, b.wikidata_id AS book_id, 'no' AS via, b.title AS source_title, b.year AS book_year
    FROM rel r JOIN ref_books b ON b.wikidata_id = r.book_override WHERE r.book_override <> ''
    UNION ALL
    SELECT s.work, 2, b.wikidata_id, 'no', s.src_label, b.year
    FROM src s JOIN ref_books b ON b.wikidata_id = s.src AND b.status = 'book'
    UNION ALL
    SELECT s.work, 3, c.wikidata_id, 'yes', s.src_label, c.year
    FROM src s JOIN ref_books p ON p.wikidata_id = s.src AND p.status = 'part'
               JOIN ref_books c ON c.wikidata_id = p.part_of
    UNION ALL
    SELECT s.work, 4, b.wikidata_id, 'yes', s.src_label, b.year
    FROM src s JOIN rel r ON r.id = s.work
               JOIN ref_books b ON b.wikidata_id = s.parent AND b.status = 'book'
    WHERE s.parent_year IS NULL OR s.parent_year <= r.year
), best AS (
    SELECT * FROM hits
    QUALIFY row_number() OVER (PARTITION BY id ORDER BY rule, book_year NULLS LAST, book_id, source_title) = 1
)
SELECT r.id, b.book_id,
       CASE WHEN b.id IS NULL THEN (SELECT no_book_title FROM params)
            ELSE (SELECT title FROM ref_books WHERE wikidata_id = b.book_id) END AS book_title,
       CASE WHEN b.id IS NULL
            THEN coalesce((SELECT min(s.src_label) FROM src s
                           WHERE s.work = r.id AND s.src_author IN (SELECT id FROM king_ids)), '')
            ELSE b.source_title END AS source_title,
       coalesce(b.via, 'no') AS via_collection
FROM rel r LEFT JOIN best b ON b.id = r.id;
