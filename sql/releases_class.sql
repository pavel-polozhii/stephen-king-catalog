-- Each record of the adaptations answer: its release kind (smallest priority wins) and its fate.
CREATE TABLE wd_adaptations_class AS
WITH ranked AS (
    SELECT ord, kind, row_number() OVER (PARTITION BY ord ORDER BY priority, kind) AS rn
    FROM wd_adaptation_labels WHERE kind IS NOT NULL
), best AS (SELECT ord, kind FROM ranked WHERE rn = 1)
SELECT a.ord, a.id, a.label, a.enwiki, r.status AS ref_status, b.kind AS best_kind,
       coalesce(b.kind <> 'excluded', false) AS is_release,
       CASE WHEN r.status = 'release' THEN 'kept'
            WHEN r.status = 'excluded' THEN 'excluded'
            WHEN coalesce(b.kind <> 'excluded', false) THEN 'candidate'
            ELSE 'not_release_kind' END AS fate
FROM wd_adaptations a
LEFT JOIN ref_adaptations r ON r.wikidata_id = a.id
LEFT JOIN best b ON b.ord = a.ord;
