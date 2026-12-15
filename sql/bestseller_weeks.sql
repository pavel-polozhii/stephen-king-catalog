-- Sheet table bestseller_weeks: Post45 hardcover weeks plus the number-one weeks of Wikipedia.
CREATE TABLE sheet_bestseller_weeks AS
SELECT book_id, title, week, CAST(substr(week, 1, 4) AS INTEGER) AS year, rank_n, "list", source
FROM (
    SELECT p.book_id, coalesce(b.title, p.post45_title) AS title, p.week, p.rank_n,
           'hardcover' AS "list", 'post45' AS source
    FROM post45_weeks p LEFT JOIN ref_books b ON b.wikidata_id = p.book_id
    UNION ALL
    SELECT w.book_id, coalesce(b.title, w.title_text), w.week, 1, 'combined', 'wikipedia'
    FROM wikipedia_king w LEFT JOIN ref_books b ON b.wikidata_id = w.book_id
)
ORDER BY week, "list", book_id, title, rank_n;
