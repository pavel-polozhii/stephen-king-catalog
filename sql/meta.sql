-- Sheet table meta: which run wrote the tables and how fresh each source is.
CREATE TABLE sheet_meta AS
SELECT "key", value FROM (
    SELECT 1 AS ord, 'run_id' AS "key", run_id AS value FROM run_info
    UNION ALL SELECT 2, 'written_at', written_at FROM run_info
    UNION ALL SELECT 3, 'wikidata_fetched_at', coalesce(min(fetched_at), '') FROM wikidata_meta
    UNION ALL SELECT 4, 'post45_last_week', coalesce(max(week), '') FROM post45_rows
    UNION ALL SELECT 5, 'wikipedia_last_week', coalesce(max(week), '') FROM wikipedia_rows
    UNION ALL SELECT 6, 'wikipedia_revision',
        coalesce((SELECT revision FROM wikipedia_pages WHERE year = (SELECT current_year FROM params)),
                 (SELECT revision FROM wikipedia_pages ORDER BY year DESC LIMIT 1), '')
    UNION ALL SELECT 7, 'pageviews_last_month', coalesce(max(month), '') FROM views_monthly
    UNION ALL SELECT 8, 'seattle_updated_at', updated_at FROM seattle_meta
    UNION ALL SELECT 9, 'seattle_last_month', coalesce(max(month), '') FROM seattle_rows
    UNION ALL SELECT 10, 'candidates_n', CAST(count(*) AS VARCHAR) FROM candidates
) ORDER BY ord;
