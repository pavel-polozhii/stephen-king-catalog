-- Sheet table adaptations: one row per known release.
CREATE TABLE sheet_adaptations AS
WITH answer AS (
    SELECT * FROM wd_adaptations QUALIFY row_number() OVER (PARTITION BY id ORDER BY ord) = 1
), names AS (
    SELECT id, name, min(pos) AS pos FROM (
        SELECT id, unnest(l) AS name, generate_subscripts(l, 1) AS pos
        FROM (SELECT id, string_split(directors, '|') AS l FROM answer)
    ) WHERE trim(name) <> '' GROUP BY id, name
), directors AS (
    SELECT id, string_agg(trim(name), ', ' ORDER BY pos) AS director FROM names GROUP BY id
)
SELECT r.wikidata_id, r.title, r.year, r.kind, coalesce(d.director, '') AS director,
       s.rt_score_n, s.metacritic_n, l.book_id, l.book_title, l.source_title, l.via_collection,
       r.relation, r.foreign_remake, coalesce(a.enwiki, '') AS enwiki
FROM ref_adaptations r
JOIN release_links l ON l.id = r.wikidata_id
LEFT JOIN answer a ON a.id = r.wikidata_id
LEFT JOIN directors d ON d.id = r.wikidata_id
LEFT JOIN release_scores s ON s.id = r.wikidata_id
WHERE r.status = 'release'
ORDER BY r.year, r.title, r.wikidata_id;
