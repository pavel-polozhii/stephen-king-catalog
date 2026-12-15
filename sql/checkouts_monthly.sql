-- Counted checkouts per book and month, split by kind of material (translations apart).
CREATE TABLE checkouts_monthly AS
WITH kept AS (
    SELECT c.book_id, c.month, c.checkouts, c.translated, coalesce(m.kind, 'other') AS kind
    FROM seattle_class c LEFT JOIN material_kinds m ON m.material = upper(c.material)
    WHERE c.fate = 'kept'
)
SELECT book_id AS item_id, month,
       sum(checkouts) FILTER (WHERE NOT translated AND kind = 'print') AS checkouts_print_n,
       sum(checkouts) FILTER (WHERE NOT translated AND kind = 'ebook') AS checkouts_ebook_n,
       sum(checkouts) FILTER (WHERE NOT translated AND kind = 'audio') AS checkouts_audio_n,
       sum(checkouts) FILTER (WHERE NOT translated AND kind NOT IN ('print', 'ebook', 'audio')) AS checkouts_other_n,
       sum(checkouts) FILTER (WHERE translated) AS checkouts_translated_n
FROM kept GROUP BY book_id, month;
