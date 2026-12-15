-- The list of new things for the weekly review issue.
INSERT INTO candidates
SELECT 'book', id, label FROM wd_books_class WHERE fate = 'candidate'
UNION
SELECT 'release', id, label FROM wd_adaptations_class WHERE fate = 'candidate'
UNION
SELECT 'release_kind', label, string_agg(DISTINCT id, ', ') FROM wd_adaptation_labels WHERE NOT known GROUP BY label
UNION
SELECT 'no1_book', title_text, week FROM wikipedia_king WHERE book_id IS NULL
UNION
SELECT 'seattle_author', creator, CAST(sum(checkouts) AS VARCHAR)
FROM seattle_rows s
WHERE creator NOT IN (SELECT creator FROM ref_seattle_authors)
  AND EXISTS (SELECT 1 FROM creator_prefixes c WHERE starts_with(upper(s.creator), c.prefix))
GROUP BY creator
UNION
SELECT 'seattle_title', title_key, CAST(sum(checkouts) AS VARCHAR)
FROM seattle_class WHERE fate = 'unmapped_title' GROUP BY title_key
UNION
SELECT 'rename', i.item_id, a.enwiki
FROM (SELECT DISTINCT item_id FROM sheet_interest) i
JOIN (SELECT id, enwiki FROM wd_books UNION ALL SELECT id, enwiki FROM wd_adaptations) a ON a.id = i.item_id
WHERE a.enwiki <> ''
  AND NOT EXISTS (SELECT 1 FROM ref_articles r WHERE r.wikidata_id = i.item_id AND r.article = a.enwiki);
