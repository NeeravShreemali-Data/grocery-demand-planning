-- The planning table: one row per item, store and full week in which the item was on sale (has a price).
CREATE OR REPLACE TABLE fct_week AS
SELECT d.series_id, d.week, CAST(SUM(d.units) AS INTEGER) AS units, ANY_VALUE(p.price) AS price,
       CAST(SUM(d.units) * ANY_VALUE(p.price) AS DOUBLE) AS sales_value
FROM stg_daily d JOIN stg_price p USING (series_id, week)
GROUP BY d.series_id, d.week HAVING COUNT(*) = 7;

CREATE OR REPLACE TABLE dim_week AS
SELECT week, MIN(day) AS week_start, MAX(day) AS week_end, EXTRACT(week FROM MAX(day)) AS week_of_year,
       SUM(snap_CA) AS snap_ca, SUM(snap_TX) AS snap_tx, SUM(snap_WI) AS snap_wi,
       COUNT(event_1) + COUNT(event_2) AS n_events,
       SUM(CASE WHEN event_type_1 = 'National' THEN 1 ELSE 0 END) AS n_national,
       STRING_AGG(event_1, ', ' ORDER BY day) AS events
FROM stg_calendar GROUP BY week HAVING COUNT(*) = 7;
