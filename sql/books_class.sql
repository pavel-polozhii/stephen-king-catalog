-- Each record of the books answer: is it a known book (and what status), an edition, a candidate or noise.
CREATE TABLE wd_books_class AS
WITH parsed AS (
    SELECT b.*, string_split(kinds, '|') AS kind_list,
           list_filter(string_split(forms, '|'), x -> x <> '') AS form_list
    FROM wd_books b
), flagged AS (
    SELECT p.*, r.status AS ref_status,
           coalesce(list_has_any(kind_list, (SELECT list(kind) FROM edition_kinds)), false) AS is_edition,
           coalesce(list_has_any(form_list, (SELECT list(form) FROM candidate_forms)), false) AS has_form,
           coalesce(list_has_any(kind_list, (SELECT list(kind) FROM candidate_kinds_without_form)), false) AS has_kind
    FROM parsed p LEFT JOIN ref_books r ON r.wikidata_id = p.id
)
SELECT ord, id, label, enwiki, ref_status, is_edition,
       (NOT is_edition AND (has_form OR (len(form_list) = 0 AND has_kind))) AS is_booklike,
       CASE WHEN ref_status IN ('book', 'cycle', 'omnibus') THEN 'kept'
            WHEN ref_status = 'part' THEN 'part_of_collection'
            WHEN ref_status = 'excluded' THEN 'excluded'
            WHEN is_edition THEN 'edition'
            WHEN NOT is_edition AND (has_form OR (len(form_list) = 0 AND has_kind)) THEN 'candidate'
            ELSE 'not_book_like' END AS fate
FROM flagged;
