-- Reasons for a red run found in the tables (reading problems of a page are added by Python).
INSERT INTO problems
SELECT 'books: Wikidata answer has no rows' WHERE NOT EXISTS (SELECT 1 FROM wd_books)
UNION ALL
SELECT 'books: ' || miss || ' of ' || known || ' known books missing from Wikidata'
FROM (SELECT count(*) AS known,
             count(*) FILTER (WHERE wikidata_id NOT IN (SELECT id FROM wd_books)) AS miss
      FROM ref_books WHERE status = 'book' AND starts_with(wikidata_id, 'Q')), params
WHERE known > 0 AND EXISTS (SELECT 1 FROM wd_books) AND miss > max_missing_share * known
UNION ALL
SELECT 'adaptations: ' || miss || ' of ' || known || ' known releases missing from Wikidata'
FROM (SELECT count(*) AS known,
             count(*) FILTER (WHERE wikidata_id NOT IN (SELECT id FROM wd_adaptations)) AS miss
      FROM ref_adaptations WHERE status = 'release' AND starts_with(wikidata_id, 'Q')), params
WHERE known > 0 AND miss > max_missing_share * known
UNION ALL
SELECT DISTINCT 'post45: unknown title ' || title FROM post45_king WHERE book_id IS NULL
UNION ALL
SELECT 'wikipedia ' || year || ': week ' || week || ' twice'
FROM wikipedia_rows GROUP BY year, week HAVING count(*) > 1
UNION ALL
SELECT 'wikipedia ' || year || ': weeks ' || prev || ' and ' || week || ' are not 7 days apart'
FROM (SELECT year, week, lag(week) OVER (PARTITION BY year ORDER BY ord) AS prev FROM wikipedia_rows)
WHERE prev IS NOT NULL AND week <> prev AND date_diff('day', CAST(prev AS DATE), CAST(week AS DATE)) <> 7
UNION ALL
SELECT 'wikipedia ' || g.year || ': ' || g.n || ' weeks in a closed year'
FROM (SELECT year, count(*) AS n FROM wikipedia_rows GROUP BY year) g
JOIN wikipedia_pages p ON p.year = g.year AND p.frozen
WHERE g.n NOT IN (SELECT weeks FROM closed_year_weeks)
UNION ALL
SELECT 'wikipedia ' || year || ': week ' || week || ' belongs to another year'
FROM wikipedia_rows WHERE CAST(substr(week, 1, 4) AS INTEGER) <> year;
