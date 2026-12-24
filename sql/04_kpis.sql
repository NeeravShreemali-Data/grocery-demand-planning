-- Forecast KPIs. One row in fct_forecast is one forecast: series, week it was made (origin), weeks ahead.
--   WMAPE = sum of absolute errors / sum of units sold
--   Bias  = sum of (forecast - sold) / sum of units sold. Above zero is too much stock, below is empty shelves
--   FVA   = forecast value added: WMAPE of the naive forecast minus WMAPE of the method. Below zero, the
--           method makes the plan worse than repeating last week
CREATE OR REPLACE VIEW long_forecast AS
UNPIVOT fct_forecast ON naive, last_year, average_4, smoothing, ml_mean, ml_median INTO NAME method VALUE forecast;

CREATE OR REPLACE TABLE kpi_cell AS        -- sums, so any grouping adds up without averaging averages
SELECT f.period, f.method, f.horizon, f.target_week, STRFTIME(w.week_end, '%Y-%m') AS month, s.state_id, s.dept_id, s.cat_id, s.store_id, COUNT(*) AS n,
       SUM(f.units) AS units, SUM(ABS(forecast - f.units)) AS abs_error, SUM(forecast - f.units) AS error,
       SUM(ABS(forecast - f.units) * f.price) AS error_value, SUM(f.units * f.price) AS sales_value
FROM long_forecast f JOIN dim_series s USING (series_id) JOIN dim_week w ON w.week = f.target_week
GROUP BY ALL;

CREATE OR REPLACE VIEW kpi_method AS
WITH m AS (SELECT period, method, SUM(abs_error) / SUM(units) AS wmape, SUM(error) / SUM(units) AS bias
           FROM kpi_cell GROUP BY ALL)
SELECT m.*, n.wmape - m.wmape AS fva FROM m JOIN m n ON n.period = m.period AND n.method = 'naive';

CREATE OR REPLACE VIEW kpi_horizon AS
SELECT period, method, horizon, SUM(abs_error) / SUM(units) AS wmape, SUM(error) / SUM(units) AS bias
FROM kpi_cell GROUP BY ALL;

CREATE OR REPLACE VIEW kpi_group AS
WITH g AS (
    SELECT method, COALESCE(cat_id, 'ALL') AS cat_id, COALESCE(dept_id, 'ALL') AS dept_id, COALESCE(store_id, 'ALL') AS store_id,
           SUM(units) AS units, SUM(abs_error) / SUM(units) AS wmape, SUM(error) / SUM(units) AS bias
    FROM kpi_cell WHERE period = 'test'
    GROUP BY method, GROUPING SETS ((cat_id), (cat_id, dept_id), (store_id)))
SELECT g.*, n.wmape - g.wmape AS fva
FROM g JOIN g n ON n.method = 'naive' AND n.cat_id = g.cat_id AND n.dept_id = g.dept_id AND n.store_id = g.store_id;
