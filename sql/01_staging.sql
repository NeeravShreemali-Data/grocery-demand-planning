-- Wide to long: one row per item, store and day. Sales come in two files (train, then the last 28 days).
CREATE OR REPLACE TABLE stg_calendar AS
SELECT CAST(date AS DATE) AS day, ROW_NUMBER() OVER (ORDER BY date) AS d, wm_yr_wk,
       DENSE_RANK() OVER (ORDER BY wm_yr_wk) AS week,
       NULLIF(event_name_1, 'NA') AS event_1, NULLIF(event_type_1, 'NA') AS event_type_1,
       NULLIF(event_name_2, 'NA') AS event_2, snap_CA, snap_TX, snap_WI
FROM read_csv('{raw}/calendar.csv', all_varchar = false);

CREATE OR REPLACE TABLE dim_series AS
SELECT ROW_NUMBER() OVER () - 1 AS series_id, item_id, dept_id, cat_id, store_id, state_id
FROM (SELECT item_id, dept_id, cat_id, store_id, state_id FROM read_csv('{raw}/sales_train_evaluation.csv', header = true)
      ORDER BY item_id, store_id);

CREATE OR REPLACE TABLE stg_price AS
SELECT s.series_id, w.week, p.sell_price AS price
FROM read_csv('{raw}/sell_prices.csv', header = true) p
JOIN dim_series s USING (item_id, store_id)
JOIN (SELECT DISTINCT wm_yr_wk, week FROM stg_calendar) w USING (wm_yr_wk);

CREATE OR REPLACE TABLE stg_daily AS
WITH long AS (
    SELECT item_id, store_id, CAST(SUBSTR(dcol, 3) AS INTEGER) AS d, units FROM (
        UNPIVOT (SELECT * EXCLUDE (dept_id, cat_id, state_id) FROM read_csv('{raw}/sales_train_evaluation.csv', header = true))
        ON COLUMNS(* EXCLUDE (item_id, store_id)) INTO NAME dcol VALUE units)
    UNION ALL
    SELECT item_id, store_id, CAST(SUBSTR(dcol, 3) AS INTEGER), units FROM (
        UNPIVOT (SELECT * EXCLUDE (dept_id, cat_id, state_id) FROM read_csv('{raw}/sales_test_evaluation.csv', header = true))
        ON COLUMNS(* EXCLUDE (item_id, store_id)) INTO NAME dcol VALUE units))
SELECT s.series_id, l.d, c.week, CAST(l.units AS INTEGER) AS units
FROM long l JOIN dim_series s USING (item_id, store_id) JOIN stg_calendar c USING (d);
