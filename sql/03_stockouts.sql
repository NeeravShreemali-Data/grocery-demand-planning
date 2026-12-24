-- Suspected stockouts. A zero can mean "nobody wanted it" or "the shelf was empty", and the data does not
-- say which. A run of zero days is flagged when the item normally sells enough that chance is a poor
-- explanation: at least 10 units would have been expected over the run, at the rate of the 56 days
-- before it. Runs longer than 28 days are kept apart as 'off sale': the item was probably dropped or
-- seasonal, not out of stock. Gaps and islands: consecutive zero days share the same (day - rank).
CREATE OR REPLACE TABLE rpt_stockouts AS
WITH listed AS (
    SELECT d.series_id, d.d, d.week, d.units,
           AVG(d.units) OVER w AS rate, COUNT(*) OVER w AS days_before
    FROM stg_daily d SEMI JOIN stg_price p ON d.series_id = p.series_id AND d.week = p.week
    WINDOW w AS (PARTITION BY d.series_id ORDER BY d.d ROWS BETWEEN 56 PRECEDING AND 1 PRECEDING)),
zeros AS (
    SELECT *, d - ROW_NUMBER() OVER (PARTITION BY series_id ORDER BY d) AS island FROM listed WHERE units = 0),
runs AS (
    SELECT series_id, MIN(d) AS first_day, MAX(d) AS last_day, COUNT(*) AS days,
           ARG_MIN(rate, d) AS rate, ARG_MIN(days_before, d) AS days_before
    FROM zeros GROUP BY series_id, island)
SELECT series_id, first_day, last_day, days, rate AS usual_units_a_day, rate * days AS units_expected,
       CASE WHEN days <= 28 THEN 'suspected stockout' ELSE 'off sale' END AS kind
FROM runs WHERE days >= 3 AND days_before = 56 AND rate * days >= 10;
