-- King rows of the number-one pages and the book of each: by link (enwiki, article, titles file),
-- by an earlier row of the same page with the same title text, by the titles file; else NULL.
CREATE TABLE wikipedia_king AS
WITH king AS (
    SELECT * FROM wikipedia_rows WHERE regexp_matches(author, (SELECT author_pattern FROM params))
), by_enwiki AS (
    SELECT enwiki AS name, min(wikidata_id) AS book_id FROM ref_books
    WHERE status IN ('book', 'cycle', 'omnibus') AND enwiki <> '' GROUP BY enwiki
), by_article AS (
    SELECT a.article AS name, min(b.wikidata_id) AS book_id
    FROM ref_articles a JOIN ref_books b ON b.wikidata_id = a.wikidata_id
    WHERE b.status IN ('book', 'cycle', 'omnibus') GROUP BY a.article
), by_title AS (
    SELECT link_or_title AS name, min(wikidata_id) AS book_id FROM ref_wikipedia_titles GROUP BY link_or_title
), linked AS (
    SELECT k.*, coalesce(e.book_id, a.book_id, t.book_id) AS link_book
    FROM king k
    LEFT JOIN by_enwiki e ON e.name = k.link
    LEFT JOIN by_article a ON a.name = k.link
    LEFT JOIN by_title t ON t.name = k.link
), earlier AS (
    SELECT x.year, x.ord, arg_max(y.link_book, y.ord) AS book_id
    FROM linked x JOIN linked y ON y.year = x.year AND y.title_text = x.title_text
                               AND y.ord < x.ord AND y.link_book IS NOT NULL
    WHERE x.link IS NULL
    GROUP BY x.year, x.ord
)
SELECT l.year, l.ord, l.week, l.title_text, l.link,
       coalesce(l.link_book, e.book_id, t.book_id) AS book_id
FROM linked l
LEFT JOIN earlier e ON e.year = l.year AND e.ord = l.ord
LEFT JOIN by_title t ON t.name = l.title_text;
