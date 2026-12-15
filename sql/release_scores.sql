-- Latest Tomatometer and Metascore of each release (the integer before % or /).
CREATE TABLE release_scores AS
WITH rt AS (
    SELECT work, TRY_CAST(regexp_extract(score, '^\s*(\d+)\s*%', 1) AS INTEGER) AS rt_score_n
    FROM wd_scores, params
    WHERE by_id = rt_reviewer AND method = rt_method
    QUALIFY row_number() OVER (PARTITION BY work ORDER BY when_at DESC NULLS LAST, ord DESC) = 1
), mc AS (
    SELECT work, TRY_CAST(regexp_extract(score, '^\s*(\d+)\s*/', 1) AS INTEGER) AS metacritic_n
    FROM wd_scores, params
    WHERE by_id = mc_reviewer AND method = mc_method
    QUALIFY row_number() OVER (PARTITION BY work ORDER BY when_at DESC NULLS LAST, ord DESC) = 1
)
SELECT coalesce(rt.work, mc.work) AS id, rt.rt_score_n, mc.metacritic_n
FROM rt FULL JOIN mc ON mc.work = rt.work;
