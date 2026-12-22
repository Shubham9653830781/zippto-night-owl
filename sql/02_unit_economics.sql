-- =====================================================================
-- 02_unit_economics.sql  ·  Zippto Night Owl  ·  Contribution margin (requirement M2)
-- Builds the margin for every delivered order, step by step:
--   GMV
--   - refund                      -> net GMV
--   - discount                    -> net goods sales
--   x 22% goods margin            -> goods margin
--   + delivery fee                -> NET REVENUE
--   - rider cost (by hour)
--   - packaging (Rs 7)
--   - night store cost (Rs 2,300 per night-enabled store per night, spread over
--     that store-night's delivered orders; day orders carry no store cost)
--                                 -> CONTRIBUTION MARGIN
-- Source of every number: data/raw/cost_sheet.json and cost_rider_by_hour.csv
-- =====================================================================

-- ---------- 0. Cost parameters (from cost_sheet.json) ----------
CREATE OR REPLACE TABLE cost_params AS
SELECT 0.22   AS goods_margin_pct,
       7.0    AS packaging_per_order,
       2300.0 AS night_store_cost_per_store_night,
       DATE '2026-09-28' AS night_launch,
       DATE '2026-11-22' AS last_night;

-- ---------- 1. Every store-night that cost money ----------
-- One row per night-enabled store per night since launch, INCLUDING nights with zero
-- orders (the cost is paid whether or not anyone orders). A "night" is the 00:00-04:00
-- window, labelled with the calendar date it falls on.
CREATE OR REPLACE TABLE store_nights AS
WITH nights AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM range(DATE '2026-09-28', DATE '2026-11-23', INTERVAL 1 DAY) t(d)
),
orders_per_night AS (
    SELECT store_id, order_date AS night_date, count(*) AS delivered_orders
    FROM orders_clean
    WHERE is_night AND is_delivered
    GROUP BY ALL
)
SELECT s.store_id, s.city, n.night_date,
       coalesce(o.delivered_orders, 0)                       AS delivered_orders,
       (SELECT night_store_cost_per_store_night FROM cost_params) AS store_cost
FROM stores s
CROSS JOIN nights n
LEFT JOIN orders_per_night o USING (store_id, night_date)
WHERE s.night_enabled;

-- ---------- 2. Margin per delivered order ----------
CREATE OR REPLACE TABLE order_economics AS
SELECT
    o.order_id, o.customer_id, o.store_id, o.city, o.order_date, o.order_hour, o.hour_band,
    o.is_night, o.week_num, o.is_post_launch, o.experiment_group, o.promo_code, o.on_time,
    o.gmv,
    o.refund_amount,
    o.net_gmv,
    o.discount,
    o.net_gmv - o.discount                                        AS net_goods_sales,
    p.goods_margin_pct * (o.net_gmv - o.discount)                 AS goods_margin,
    o.delivery_fee,
    p.goods_margin_pct * (o.net_gmv - o.discount) + o.delivery_fee AS net_revenue,
    rc.rider_cost_per_order                                       AS rider_cost,
    p.packaging_per_order                                         AS packaging_cost,
    CASE WHEN o.is_night THEN sn.store_cost / sn.delivered_orders ELSE 0 END AS store_cost,
    -- contribution margin = net revenue - all variable and night-specific costs
    p.goods_margin_pct * (o.net_gmv - o.discount) + o.delivery_fee
      - rc.rider_cost_per_order
      - p.packaging_per_order
      - CASE WHEN o.is_night THEN sn.store_cost / sn.delivered_orders ELSE 0 END AS contribution_margin,
    -- sensitivity: treat a refund as cash fully lost (goods written off), not as a reversed sale
    p.goods_margin_pct * (o.gmv - o.discount) - o.refund_amount + o.delivery_fee
      - rc.rider_cost_per_order
      - p.packaging_per_order
      - CASE WHEN o.is_night THEN sn.store_cost / sn.delivered_orders ELSE 0 END AS contribution_margin_refund_cash
FROM orders_clean o
CROSS JOIN cost_params p
JOIN rider_cost rc ON rc.hour = o.order_hour
LEFT JOIN store_nights sn ON sn.store_id = o.store_id AND sn.night_date = o.order_date AND o.is_night
WHERE o.is_delivered;

-- ---------- 3. Margin build-up by hour band (post-launch weeks 9-16, like for like) ----------
-- Store cost is taken from store_nights (the full cost actually paid), not from the
-- per-order allocation, so the total is right even if some store-night had no orders.
CREATE OR REPLACE TABLE econ_by_band AS
WITH b AS (
    SELECT hour_band,
           count(*)                  AS orders,
           sum(gmv)                  AS gmv,
           sum(refund_amount)        AS refunds,
           sum(discount)             AS discounts,
           sum(goods_margin)         AS goods_margin,
           sum(delivery_fee)         AS delivery_fees,
           sum(net_revenue)          AS net_revenue,
           sum(rider_cost)           AS rider_cost,
           sum(packaging_cost)       AS packaging_cost
    FROM order_economics WHERE is_post_launch
    GROUP BY 1
)
SELECT b.*,
       CASE WHEN hour_band LIKE '1 Night%' THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END AS store_cost
FROM b;

CREATE OR REPLACE TABLE econ_by_band_per_order AS
SELECT hour_band, orders,
       round(gmv / orders, 2)                          AS aov,
       round(refunds / orders, 2)                      AS refund_per_order,
       round(discounts / orders, 2)                    AS discount_per_order,
       round(goods_margin / orders, 2)                 AS goods_margin_per_order,
       round(delivery_fees / orders, 2)                AS delivery_fee_per_order,
       round(net_revenue / orders, 2)                  AS net_revenue_per_order,
       round(rider_cost / orders, 2)                   AS rider_cost_per_order,
       round(packaging_cost / orders, 2)               AS packaging_per_order,
       round(store_cost / orders, 2)                   AS store_cost_per_order,
       round((net_revenue - rider_cost - packaging_cost - store_cost) / orders, 2) AS cm_per_order,
       round((net_revenue - rider_cost - packaging_cost - store_cost), 0)          AS cm_total,
       round(100 * (net_revenue - rider_cost - packaging_cost - store_cost) / gmv, 2) AS cm_pct_of_gmv
FROM econ_by_band
UNION ALL
SELECT 'All day (06-24)', sum(orders),
       round(sum(gmv) / sum(orders), 2), round(sum(refunds) / sum(orders), 2),
       round(sum(discounts) / sum(orders), 2), round(sum(goods_margin) / sum(orders), 2),
       round(sum(delivery_fees) / sum(orders), 2), round(sum(net_revenue) / sum(orders), 2),
       round(sum(rider_cost) / sum(orders), 2), round(sum(packaging_cost) / sum(orders), 2),
       0, round(sum(net_revenue - rider_cost - packaging_cost) / sum(orders), 2),
       round(sum(net_revenue - rider_cost - packaging_cost), 0),
       round(100 * sum(net_revenue - rider_cost - packaging_cost) / sum(gmv), 2)
FROM econ_by_band WHERE hour_band NOT LIKE '1 Night%'
ORDER BY 1;

-- ---------- 4. By city x night/day (post-launch) ----------
CREATE OR REPLACE TABLE econ_by_city AS
WITH oe AS (
    SELECT city, is_night, count(*) AS orders, sum(gmv) AS gmv,
           sum(net_revenue) AS net_revenue, sum(rider_cost) AS rider_cost, sum(packaging_cost) AS packaging_cost
    FROM order_economics WHERE is_post_launch GROUP BY ALL
),
sc AS (SELECT city, sum(store_cost) AS store_cost, count(*) AS store_nights FROM store_nights GROUP BY 1)
SELECT oe.city,
       CASE WHEN oe.is_night THEN 'Night (00-04)' ELSE 'Day (06-24)' END AS period,
       oe.orders,
       round(oe.gmv / oe.orders, 2)                         AS aov,
       round(oe.net_revenue / oe.orders, 2)                 AS net_revenue_per_order,
       round(oe.rider_cost / oe.orders, 2)                  AS rider_cost_per_order,
       round(oe.packaging_cost / oe.orders, 2)              AS packaging_per_order,
       round(CASE WHEN oe.is_night THEN sc.store_cost ELSE 0 END / oe.orders, 2) AS store_cost_per_order,
       round((oe.net_revenue - oe.rider_cost - oe.packaging_cost
              - CASE WHEN oe.is_night THEN sc.store_cost ELSE 0 END) / oe.orders, 2) AS cm_per_order,
       round(oe.net_revenue - oe.rider_cost - oe.packaging_cost
             - CASE WHEN oe.is_night THEN sc.store_cost ELSE 0 END, 0)          AS cm_total,
       CASE WHEN oe.is_night THEN round(oe.orders / sc.store_nights, 1) END     AS orders_per_store_night
FROM oe JOIN sc USING (city)
ORDER BY city, period DESC;

-- ---------- 5. Full hour band x city grid (post-launch), CM per order ----------
CREATE OR REPLACE TABLE econ_band_city AS
WITH oe AS (
    SELECT hour_band, city, count(*) AS orders,
           sum(net_revenue - rider_cost - packaging_cost) AS cm_before_store
    FROM order_economics WHERE is_post_launch GROUP BY ALL
),
sc AS (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY 1)
SELECT hour_band, city, orders,
       round((cm_before_store - CASE WHEN hour_band LIKE '1 Night%' THEN sc.store_cost ELSE 0 END) / orders, 2) AS cm_per_order
FROM oe JOIN sc USING (city)
ORDER BY hour_band, city;

-- ---------- 6. Night economics by experiment group ----------
-- Free-delivery customers pay Rs 0 at night instead of Rs 25, so the same order earns less.
CREATE OR REPLACE TABLE econ_night_by_group AS
SELECT experiment_group,
       count(*)                                   AS night_orders,
       round(avg(gmv), 2)                         AS aov,
       round(avg(net_revenue), 2)                 AS net_revenue_per_order,
       round(avg(delivery_fee), 2)                AS delivery_fee_per_order,
       round(avg(rider_cost + packaging_cost), 2) AS rider_and_packaging_per_order,
       round(avg(store_cost), 2)                  AS store_cost_per_order,
       round(avg(contribution_margin), 2)         AS cm_per_order,
       round(sum(contribution_margin), 0)         AS cm_total
FROM order_economics
WHERE is_night
GROUP BY 1 ORDER BY 1;

-- ---------- 7. Night margin by week (does it improve as the service matures?) ----------
CREATE OR REPLACE TABLE econ_night_by_week AS
WITH oe AS (
    SELECT week_num, count(*) AS orders, sum(net_revenue - rider_cost - packaging_cost) AS cm_before_store
    FROM order_economics WHERE is_night GROUP BY 1
),
sc AS (
    SELECT CAST(floor(datediff('day', DATE '2026-08-03', night_date) / 7) + 1 AS INTEGER) AS week_num,
           sum(store_cost) AS store_cost, count(*) AS store_nights
    FROM store_nights GROUP BY 1
)
SELECT week_num, orders,
       round(orders / store_nights, 1)                         AS orders_per_store_night,
       round(cm_before_store / orders, 2)                      AS cm_before_store_per_order,
       round(store_cost / orders, 2)                           AS store_cost_per_order,
       round((cm_before_store - store_cost) / orders, 2)       AS cm_per_order,
       round(cm_before_store - store_cost, 0)                  AS cm_total
FROM oe JOIN sc USING (week_num)
ORDER BY week_num;

-- ---------- 8. Break-even: orders per store-night needed for night CM = 0 ----------
-- break-even orders = store cost / (CM per order before store cost)
CREATE OR REPLACE TABLE night_breakeven AS
WITH g AS (
    SELECT coalesce(experiment_group, 'all') AS experiment_group,
           avg(net_revenue - rider_cost - packaging_cost) AS cm_before_store_per_order
    FROM order_economics WHERE is_night
    GROUP BY GROUPING SETS ((experiment_group), ())
)
SELECT experiment_group,
       round(cm_before_store_per_order, 2)                                     AS cm_before_store_per_order,
       round((SELECT night_store_cost_per_store_night FROM cost_params) / cm_before_store_per_order, 1) AS breakeven_orders_per_store_night,
       (SELECT round(avg(delivered_orders), 1) FROM store_nights)              AS actual_orders_per_store_night
FROM g ORDER BY 1;

-- share of the 896 store-nights whose orders covered the Rs 2,300 (exact, per store-night)
CREATE OR REPLACE TABLE store_night_profitability AS
WITH s AS (
    SELECT sn.store_id, sn.city, sn.night_date, sn.delivered_orders, sn.store_cost,
           coalesce(sum(oe.net_revenue - oe.rider_cost - oe.packaging_cost), 0) AS cm_before_store
    FROM store_nights sn
    LEFT JOIN order_economics oe
           ON oe.store_id = sn.store_id AND oe.order_date = sn.night_date AND oe.is_night
    GROUP BY ALL
)
SELECT coalesce(city, 'All cities') AS city,
       count(*)                                                        AS store_nights,
       round(avg(delivered_orders), 1)                                 AS avg_orders,
       round(100.0 * avg(CASE WHEN cm_before_store >= store_cost THEN 1 ELSE 0 END), 1) AS pct_profitable,
       round(sum(cm_before_store - store_cost), 0)                     AS night_cm_total
FROM s
GROUP BY GROUPING SETS ((city), ())
ORDER BY city;

-- ---------- 8b. City x experiment group (night) ----------
CREATE OR REPLACE TABLE econ_night_city_group AS
SELECT city, experiment_group, count(*) AS night_orders,
       round(avg(contribution_margin), 2) AS cm_per_order,
       round(sum(contribution_margin), 0) AS cm_total
FROM order_economics WHERE is_night
GROUP BY ALL ORDER BY city, experiment_group;

-- ---------- 8c. Sensitivity: how refunds are costed ----------
-- Main method: a refund reverses part of the sale (22% margin lost on the refunded amount).
-- Harsher method: the refunded cash is lost in full (groceries written off).
CREATE OR REPLACE TABLE econ_refund_sensitivity AS
SELECT CASE WHEN is_night THEN 'Night (00-04)' ELSE 'Day (06-24)' END AS period,
       round(avg(contribution_margin), 2)             AS cm_per_order_main,
       round(avg(contribution_margin_refund_cash), 2) AS cm_per_order_refund_as_cash_loss
FROM order_economics WHERE is_post_launch
GROUP BY 1 ORDER BY 1;

-- ---------- 8d. Service quality, night vs day (post-launch) ----------
CREATE OR REPLACE TABLE night_vs_day_quality AS
SELECT CASE WHEN is_night THEN 'Night (00-04)' ELSE 'Day (06-24)' END AS period,
       round(100.0 * avg(CASE WHEN on_time THEN 1 ELSE 0 END), 1)          AS on_time_pct,
       round(100.0 * avg(CASE WHEN refund_amount > 0 THEN 1 ELSE 0 END), 2) AS refund_rate_pct,
       round(avg(gmv), 2) AS aov
FROM order_economics WHERE is_post_launch
GROUP BY 1 ORDER BY 1;

-- ---------- 9. Checks: the margin build-up must reconcile (all should be 0) ----------
CREATE OR REPLACE TABLE econ_checks AS
SELECT 'store cost allocated to orders vs paid (Rs)' AS check_name,
       round((SELECT sum(store_cost) FROM order_economics) - (SELECT sum(store_cost) FROM store_nights), 2) AS diff
UNION ALL SELECT 'delivered orders missing from order_economics',
       (SELECT count(*) FROM orders_clean WHERE is_delivered) - (SELECT count(*) FROM order_economics)
UNION ALL SELECT 'orders with no rider cost', (SELECT count(*) FROM order_economics WHERE rider_cost IS NULL)
UNION ALL SELECT 'night orders with no store cost', (SELECT count(*) FROM order_economics WHERE is_night AND (store_cost IS NULL OR store_cost = 0))
UNION ALL SELECT 'CM != revenue - costs (Rs, summed abs)',
       round((SELECT sum(abs(contribution_margin - (net_revenue - rider_cost - packaging_cost - store_cost))) FROM order_economics), 4);
