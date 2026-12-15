-- King rows of Post45 (exact author strings), their book, and one row per book and week (lowest rank).
CREATE TABLE post45_king AS
SELECT p.week, p.rank_n, p.title, t.wikidata_id AS book_id
FROM post45_rows p
LEFT JOIN ref_post45_books t ON t.post45_title = p.lookup_title
WHERE p.author IN (SELECT author FROM post45_authors);

CREATE TABLE post45_weeks AS
SELECT book_id, week, min(rank_n) AS rank_n, min(title) AS post45_title
FROM post45_king WHERE book_id IS NOT NULL
GROUP BY book_id, week;
