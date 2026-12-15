-- Sheet table interest: one row per item and month with page views or counted checkouts.
CREATE TABLE sheet_interest AS
WITH keys AS (
    SELECT item_id, month FROM views_monthly
    UNION
    SELECT item_id, month FROM checkouts_monthly WHERE item_id IN (SELECT id FROM interest_items)
), kinds AS (
    SELECT item_id, any_value(item_kind) AS item_kind FROM views_monthly GROUP BY item_id
)
SELECT k.item_id, coalesce(kd.item_kind, 'book') AS item_kind, k.month,
       coalesce(v.views_n, 0) AS views_n,
       coalesce(c.checkouts_print_n, 0) AS checkouts_print_n,
       coalesce(c.checkouts_ebook_n, 0) AS checkouts_ebook_n,
       coalesce(c.checkouts_audio_n, 0) AS checkouts_audio_n,
       coalesce(c.checkouts_other_n, 0) AS checkouts_other_n,
       coalesce(c.checkouts_translated_n, 0) AS checkouts_translated_n,
       CASE WHEN month_index(k.month) <= month_index(p.last_complete_month)
             AND month_index(k.month) > month_index(p.last_complete_month) - p.window_months
            THEN 'yes' ELSE 'no' END AS in_last12_views,
       CASE WHEN month_index(k.month) <= month_index((SELECT max(month) FROM seattle_rows))
             AND month_index(k.month) > month_index((SELECT max(month) FROM seattle_rows)) - p.window_months
            THEN 'yes' ELSE 'no' END AS in_last12_checkouts
FROM keys k CROSS JOIN params p
LEFT JOIN kinds kd ON kd.item_id = k.item_id
LEFT JOIN views_monthly v ON v.item_id = k.item_id AND v.month = k.month
LEFT JOIN checkouts_monthly c ON c.item_id = k.item_id AND c.month = k.month
ORDER BY k.item_id, k.month;
