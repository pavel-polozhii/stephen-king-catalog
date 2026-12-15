-- Sheet table cleaning_log: arrived = kept + dropped for every source.
CREATE TABLE sheet_cleaning_log AS
WITH books_reasons(r) AS (VALUES ('part_of_collection'), ('excluded'), ('edition'), ('candidate'), ('not_book_like')),
releases_reasons(r) AS (VALUES ('excluded'), ('candidate'), ('not_release_kind')),
seattle_reasons(r) AS (VALUES ('namesake'), ('unknown_author'), ('unmapped_title'), ('not_a_book'),
                              ('coauthor_other_book')),
pageview_reasons(r) AS (VALUES ('outside_period'), ('incomplete_month')),
seattle_steps(step) AS (VALUES ('rows'), ('checkouts')),
log AS (
    SELECT 'wikidata_books' AS source, 'arrived' AS step, '' AS reason, count(*) AS rows_n FROM wd_books_class
    UNION ALL SELECT 'wikidata_books', 'kept', '', count(*) FROM wd_books_class WHERE fate = 'kept'
    UNION ALL SELECT 'wikidata_books', 'dropped', r, count(c.ord)
              FROM books_reasons LEFT JOIN wd_books_class c ON c.fate = r GROUP BY r
    UNION ALL SELECT 'wikidata_books', 'known_missing', '', count(*) FROM ref_books
              WHERE status IN ('book', 'cycle', 'omnibus') AND starts_with(wikidata_id, 'Q')
                AND wikidata_id NOT IN (SELECT id FROM wd_books)
    UNION ALL SELECT 'wikidata_adaptations', 'arrived', '', count(*) FROM wd_adaptations_class
    UNION ALL SELECT 'wikidata_adaptations', 'kept', '', count(*) FROM wd_adaptations_class WHERE fate = 'kept'
    UNION ALL SELECT 'wikidata_adaptations', 'dropped', r, count(c.ord)
              FROM releases_reasons LEFT JOIN wd_adaptations_class c ON c.fate = r GROUP BY r
    UNION ALL SELECT 'wikidata_adaptations', 'known_missing', '', count(*) FROM ref_adaptations
              WHERE status = 'release' AND starts_with(wikidata_id, 'Q')
                AND wikidata_id NOT IN (SELECT id FROM wd_adaptations)
    UNION ALL SELECT 'post45', 'arrived', '', count(*) FROM post45_rows
    UNION ALL SELECT 'post45', 'kept', '', count(*) FROM post45_king
    UNION ALL SELECT 'post45', 'dropped', 'other_author',
                     (SELECT count(*) FROM post45_rows) - (SELECT count(*) FROM post45_king)
    UNION ALL SELECT 'wikipedia', 'arrived', '', count(*) FROM wikipedia_rows
    UNION ALL SELECT 'wikipedia', 'kept', '', count(*) FROM wikipedia_king
    UNION ALL SELECT 'wikipedia', 'dropped', 'other_author',
                     (SELECT count(*) FROM wikipedia_rows) - (SELECT count(*) FROM wikipedia_king)
    UNION ALL SELECT 'wikipedia', 'note', 'week_link_differs', count(*) FROM wikipedia_rows
              WHERE link_week IS NOT NULL AND link_week <> week
    UNION ALL SELECT 'seattle', step, 'arrived',
                     CASE WHEN step = 'rows' THEN count(*) ELSE sum(checkouts) END
              FROM seattle_steps, seattle_class GROUP BY step
    UNION ALL SELECT 'seattle', step, 'kept',
                     CASE WHEN step = 'rows' THEN count(*) ELSE coalesce(sum(checkouts), 0) END
              FROM seattle_steps, seattle_class WHERE fate = 'kept' GROUP BY step
    UNION ALL SELECT 'seattle', step, r,
                     CASE WHEN step = 'rows' THEN count(c.ord) ELSE coalesce(sum(c.checkouts), 0) END
              FROM seattle_steps CROSS JOIN seattle_reasons LEFT JOIN seattle_class c ON c.fate = r
              GROUP BY step, r
    UNION ALL SELECT 'pageviews', 'arrived', '', count(*) FROM pageview_class
    UNION ALL SELECT 'pageviews', 'kept', '', count(*) FROM pageview_class WHERE fate = 'kept'
    UNION ALL SELECT 'pageviews', 'dropped', r, count(c.fate)
              FROM pageview_reasons LEFT JOIN pageview_class c ON c.fate = r GROUP BY r
)
SELECT source, step, reason, CAST(rows_n AS BIGINT) AS rows_n FROM log ORDER BY source, step, reason;
