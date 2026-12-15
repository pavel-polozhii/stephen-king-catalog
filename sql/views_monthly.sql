-- Page views: each item-month read gets a fate; kept months of interest items are summed per item and month.
CREATE TABLE interest_items AS
SELECT wikidata_id AS id FROM ref_books WHERE status IN ('book', 'cycle')
UNION
SELECT wikidata_id FROM ref_adaptations WHERE status = 'release';

CREATE TABLE pageview_class AS
SELECT v.*,
       CASE WHEN (from_month IS NOT NULL AND month < from_month) OR (to_month IS NOT NULL AND month > to_month)
                 THEN 'outside_period'
            WHEN month > p.last_complete_month THEN 'incomplete_month'
            ELSE 'kept' END AS fate
FROM pageview_rows v CROSS JOIN params p;

CREATE TABLE views_monthly AS
SELECT item_id, CASE WHEN bool_or(article_kind = 'book') THEN 'book' ELSE 'adaptation' END AS item_kind,
       month, sum(views) AS views_n
FROM pageview_class
WHERE fate = 'kept' AND item_id IN (SELECT id FROM interest_items)
GROUP BY item_id, month;
