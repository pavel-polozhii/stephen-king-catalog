-- Each Seattle row: its fate (the first failing rule), the book of its title, translated or not.
CREATE TABLE seattle_class AS
SELECT s.ord, s.title_key, s.creator, s.material, s.month, s.checkouts,
       nullif(t.wikidata_id, '') AS book_id,
       coalesce(t.translation = 'yes', false) AS translated,
       CASE WHEN a.status = 'excluded' THEN 'namesake'
            WHEN a.creator IS NULL THEN 'unknown_author'
            WHEN t.title_key IS NULL THEN 'unmapped_title'
            WHEN nullif(t.wikidata_id, '') IS NULL THEN 'not_a_book'
            WHEN a.status = 'coauthor' AND NOT coalesce(starts_with(b.signature, p.co_authored_prefix), false)
                 THEN 'coauthor_other_book'
            ELSE 'kept' END AS fate
FROM seattle_rows s CROSS JOIN params p
LEFT JOIN ref_seattle_authors a ON a.creator = s.creator
LEFT JOIN ref_seattle_titles t ON t.title_key = s.title_key
LEFT JOIN ref_books b ON b.wikidata_id = t.wikidata_id;
