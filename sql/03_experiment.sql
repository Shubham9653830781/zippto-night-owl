-- =====================================================================
-- 03_experiment.sql  ·  Zippto Night Owl  ·  Free-delivery experiment (requirement M4)
-- Unit of randomisation = customer. All 42,000 customers were assigned on 28 Sep 2026
-- (the night launch). Analysis is intention-to-treat (ITT): every assigned customer
-- counts, including those who never ordered, so nobody "self-selects" into a group.
--   pre  = weeks 1-8  (3 Aug - 27 Sep): before the experiment -> balance checks
--   post = weeks 9-16 (28 Sep - 22 Nov): during the experiment -> effects
-- The statistics (tests, confidence intervals) are computed in src/experiment.py.
-- =====================================================================

-- ---------- 1. One row per assigned customer ----------
CREATE OR REPLACE TABLE exp_customers AS
WITH pre AS (
    SELECT customer_id,
           count(*)                                    AS pre_orders,
           sum(gmv)                                    AS pre_gmv,
           count(DISTINCT week_num)                    AS pre_active_weeks
    FROM order_economics
    WHERE NOT is_post_launch
    GROUP BY 1
),
post AS (
    SELECT customer_id,
           count(*) FILTER (WHERE is_night)                          AS night_orders,
           count(*) FILTER (WHERE NOT is_night)                      AS day_orders,
           count(*)                                                  AS all_orders,
           sum(gmv) FILTER (WHERE is_night)                          AS night_gmv,
           sum(gmv) FILTER (WHERE NOT is_night)                      AS day_gmv,
           -- margin as allocated in M2 (store cost shared per store-night)
           sum(contribution_margin) FILTER (WHERE is_night)          AS night_cm_allocated,
           sum(contribution_margin) FILTER (WHERE NOT is_night)      AS day_cm,
           -- margin before the fixed night store cost: what one more or one fewer order
           -- actually changes, because the store is open (and paid) either way
           sum(net_revenue - rider_cost - packaging_cost) FILTER (WHERE is_night) AS night_cm_before_store,
           sum(delivery_fee) FILTER (WHERE is_night)                 AS night_fees
    FROM order_economics
    WHERE is_post_launch
    GROUP BY 1
),
cancels AS (
    SELECT customer_id, count(*) AS post_night_cancels
    FROM orders_clean
    WHERE is_post_launch AND is_night AND NOT is_delivered
    GROUP BY 1
)
SELECT e.customer_id, e.experiment_group,
       e.experiment_group = 'free_delivery'                 AS treated,
       c.city, c.signup_date,
       datediff('day', c.signup_date, DATE '2026-09-28')    AS tenure_days_at_assignment,
       coalesce(pre.pre_orders, 0)                          AS pre_orders,
       coalesce(pre.pre_gmv, 0)                             AS pre_gmv,
       coalesce(pre.pre_active_weeks, 0)                    AS pre_active_weeks,
       coalesce(pre.pre_orders, 0) > 0                      AS pre_active,
       coalesce(post.night_orders, 0)                       AS night_orders,
       coalesce(post.day_orders, 0)                         AS day_orders,
       coalesce(post.all_orders, 0)                         AS all_orders,
       coalesce(post.night_orders, 0) > 0                   AS night_converted,
       coalesce(post.night_gmv, 0)                          AS night_gmv,
       coalesce(post.day_gmv, 0)                            AS day_gmv,
       coalesce(post.night_cm_allocated, 0)                 AS night_cm_allocated,
       coalesce(post.day_cm, 0)                             AS day_cm,
       coalesce(post.night_cm_allocated, 0) + coalesce(post.day_cm, 0)    AS total_cm_allocated,
       coalesce(post.night_cm_before_store, 0)              AS night_cm_before_store,
       coalesce(post.night_cm_before_store, 0) + coalesce(post.day_cm, 0) AS total_cm_before_store,
       coalesce(post.night_fees, 0)                         AS night_fees,
       coalesce(cancels.post_night_cancels, 0)              AS post_night_cancels
FROM experiment e
JOIN customers c USING (customer_id)
LEFT JOIN pre     USING (customer_id)
LEFT JOIN post    USING (customer_id)
LEFT JOIN cancels USING (customer_id);

-- ---------- 2. Customer x week, for the novelty check (post weeks 9-16) ----------
-- Every customer gets a row for every post week (zeros included), so weekly means are ITT.
CREATE OR REPLACE TABLE exp_customer_weeks AS
WITH weeks AS (SELECT range AS week_num FROM range(9, 17)),
wk AS (
    SELECT customer_id, week_num,
           count(*) FILTER (WHERE is_night)     AS night_orders,
           count(*) FILTER (WHERE NOT is_night) AS day_orders,
           sum(gmv) FILTER (WHERE is_night)     AS night_gmv
    FROM order_economics WHERE is_post_launch
    GROUP BY ALL
)
SELECT e.customer_id, e.experiment_group, w.week_num,
       coalesce(wk.night_orders, 0) AS night_orders,
       coalesce(wk.day_orders, 0)   AS day_orders,
       coalesce(wk.night_gmv, 0)    AS night_gmv,
       coalesce(wk.night_orders, 0) > 0 AS night_active
FROM experiment e
CROSS JOIN weeks w
LEFT JOIN wk ON wk.customer_id = e.customer_id AND wk.week_num = w.week_num;

-- ---------- 3. Checks (all should be 0) ----------
CREATE OR REPLACE TABLE exp_checks AS
SELECT 'customers in experiment table vs assigned' AS check_name,
       (SELECT count(*) FROM exp_customers) - (SELECT count(*) FROM experiment) AS diff
UNION ALL SELECT 'post night orders: customer table vs order table',
       (SELECT sum(night_orders) FROM exp_customers) - (SELECT count(*) FROM order_economics WHERE is_post_launch AND is_night)
UNION ALL SELECT 'post day orders: customer table vs order table',
       (SELECT sum(day_orders) FROM exp_customers) - (SELECT count(*) FROM order_economics WHERE is_post_launch AND NOT is_night)
UNION ALL SELECT 'night CM: customer table vs M2 total (Rs)',
       round((SELECT sum(night_cm_allocated) FROM exp_customers) - (SELECT sum(contribution_margin) FROM order_economics WHERE is_night), 2)
UNION ALL SELECT 'customer-week rows vs 42,000 x 8',
       (SELECT count(*) FROM exp_customer_weeks) - 42000 * 8
UNION ALL SELECT 'customers who signed up after assignment',
       (SELECT count(*) FROM exp_customers WHERE tenure_days_at_assignment < 0);
