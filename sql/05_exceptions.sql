-- The exception list. Every 4 weeks, forecasts for the 4 weeks just ended are compared with sales and
-- ranked by the value of the error (units x shelf price). Each planner looks after one category.
CREATE OR REPLACE TABLE rpt_review AS
WITH weekly AS (
    SELECT f.series_id, (f.origin - {first}) // 4 + 1 AS review, f.target_week, f.units, f.price, f.{method} AS forecast,
           p.price AS price_before
    FROM fct_forecast f JOIN stg_price p ON p.series_id = f.series_id AND p.week = f.origin
    WHERE f.period = 'test' AND (f.origin - {first}) % 4 = 0),
item AS (
    SELECT series_id, review, MIN(target_week) AS from_week, MAX(target_week) AS to_week, SUM(units) AS units, SUM(forecast) AS forecast,
           SUM(ABS(forecast - units)) AS abs_error, SUM(ABS(forecast - units) * price) AS error_value,
           MAX(ABS(price / price_before - 1)) AS price_change
    FROM weekly GROUP BY series_id, review HAVING COUNT(*) = 4),
bias AS (   -- the last 8 one-week-ahead forecasts up to the end of the review
    SELECT i.series_id, i.review, COUNT(*) AS n, SUM(f.{method} - f.units) / NULLIF(SUM(f.units), 0) AS bias_8w,
           GREATEST(SUM(CASE WHEN f.{method} > f.units THEN 1 ELSE 0 END), SUM(CASE WHEN f.{method} < f.units THEN 1 ELSE 0 END)) AS same_side
    FROM item i JOIN fct_forecast f ON f.series_id = i.series_id AND f.horizon = 1 AND f.target_week BETWEEN i.to_week - 7 AND i.to_week
    GROUP BY ALL),
gap AS (    -- runs of zero-sales days that touch the 4 weeks
    SELECT i.series_id, i.review, MAX(CASE WHEN o.kind = 'suspected stockout' THEN 1 ELSE 0 END) AS stockout, MAX(CASE WHEN o.kind = 'off sale' THEN 1 ELSE 0 END) AS off_sale
    FROM item i JOIN rpt_stockouts o ON o.series_id = i.series_id AND o.first_day <= i.to_week * 7 AND o.last_day > (i.from_week - 1) * 7
    GROUP BY ALL)
SELECT i.*, b.bias_8w, b.same_side, COALESCE(g.stockout, 0) AS stockout, COALESCE(g.off_sale, 0) AS off_sale,
       CASE WHEN g.off_sale = 1 THEN 'Off sale'
            WHEN g.stockout = 1 THEN 'Suspected stockout'
            WHEN i.price_change >= .05 THEN 'Price change'
            WHEN b.same_side >= 7 AND ABS(b.bias_8w) >= .2 THEN 'Persistent bias'
            ELSE 'No single reason' END AS reason,
       s.cat_id, s.dept_id, s.store_id, s.item_id,
       ROW_NUMBER() OVER (PARTITION BY i.review, s.cat_id ORDER BY i.error_value DESC, i.series_id) AS rank_in_category
FROM item i JOIN dim_series s USING (series_id) LEFT JOIN bias b USING (series_id, review) LEFT JOIN gap g USING (series_id, review);
