-- Every kind label of every record of the adaptations answer, looked up in release_kinds.csv.
-- known = false: the label is not in the file (a candidate); an empty kind in the file is ignored.
CREATE TABLE wd_adaptation_labels AS
SELECT a.ord, a.id, a.label, k.label IS NOT NULL AS known, nullif(k.kind, '') AS kind, k.priority
FROM (SELECT ord, id, unnest(string_split(kinds, '|')) AS label FROM wd_adaptations) a
LEFT JOIN ref_release_kinds k ON k.label = a.label
WHERE a.label <> '';
