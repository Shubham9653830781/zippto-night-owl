-- =====================================================================
-- 04_questions.sql  ·  Zippto Night Owl  ·  The 12 business questions (requirement M3)
-- Definitions from questions.md:
--   Night = orders placed 00:00-04:00 IST (is_night: hour < 4); everything else is day.
--   Since launch = orders placed on or after 28 Sep 2026 00:00 IST (is_post_launch).
--   Cleaned data: delivered orders only; duplicates, test orders, city spellings fixed;
--   timestamps in IST; refunds linked to their order by order_id.
-- Each answer is one query below, and run_pipeline.py writes them all to outputs/answers.md.
-- =====================================================================

CREATE OR REPLACE TABLE answers (q INTEGER, question VARCHAR, answer VARCHAR, detail VARCHAR);

-- Q1. Delivered orders after cleaning, all 16 weeks
INSERT INTO answers
SELECT 1, 'Delivered orders after cleaning (all 16 weeks)',
       format('{:,}', count(*)),
       'orders_clean where status = DELIVERED; 340,249 raw rows -> 325,642 real orders, of which 8,661 cancelled'
FROM orders_clean WHERE is_delivered;

-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked
INSERT INTO answers
SELECT 2, 'Net GMV (GMV - refunds) by city since launch, ranked',
       string_agg(format('{}. {} Rs {:,.2f}', rk, city, net_gmv), '; ' ORDER BY rk),
       'delivered orders since launch; refunds attached to their original order'
FROM (
    SELECT city, sum(gmv - refund_amount) AS net_gmv,
           rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rk
    FROM orders_clean WHERE is_delivered AND is_post_launch
    GROUP BY city
);

-- Q3. Share of orders since launch that are night orders
INSERT INTO answers
SELECT 3, 'Share of delivered orders since launch that are night orders',
       format('{:.2f}%', 100.0 * count(*) FILTER (WHERE is_night) / count(*)),
       format('{:,} night of {:,} delivered orders since launch ({:.2f}% if cancelled orders are counted too)',
              count(*) FILTER (WHERE is_night), count(*),
              (SELECT 100.0 * avg(CASE WHEN is_night THEN 1 ELSE 0 END) FROM orders_clean WHERE is_post_launch))
FROM orders_clean WHERE is_delivered AND is_post_launch;

-- Q4. Average order value (GMV) of night and day orders since launch
INSERT INTO answers
SELECT 4, 'AOV (GMV per order) since launch, night vs day',
       format('Night Rs {:.2f}; Day Rs {:.2f}',
              avg(gmv) FILTER (WHERE is_night), avg(gmv) FILTER (WHERE NOT is_night)),
       'GMV before refunds and discounts, delivered orders'
FROM orders_clean WHERE is_delivered AND is_post_launch;

-- Q5. On-time % (delivered within promised minutes), night vs day since launch
INSERT INTO answers
SELECT 5, 'On-time % since launch, night vs day',
       format('Night {:.2f}%; Day {:.2f}%',
              100.0 * avg(CASE WHEN on_time THEN 1 ELSE 0 END) FILTER (WHERE is_night),
              100.0 * avg(CASE WHEN on_time THEN 1 ELSE 0 END) FILTER (WHERE NOT is_night)),
       'on_time = delivered_minutes <= promised_minutes'
FROM orders_clean WHERE is_delivered AND is_post_launch;

-- Q6. Contribution margin per order, night vs day since launch
-- Store cost = every night-enabled store-night since launch (zero-order nights included),
-- taken from store_nights so nothing is lost even if a store-night had no orders.
INSERT INTO answers
SELECT 6, 'Contribution margin per order since launch, night vs day',
       format('Night Rs {:.2f}; Day Rs {:.2f}',
              (sum(net_revenue - rider_cost - packaging_cost) FILTER (WHERE is_night)
                 - (SELECT sum(store_cost) FROM store_nights)) / count(*) FILTER (WHERE is_night),
              sum(net_revenue - rider_cost - packaging_cost) FILTER (WHERE NOT is_night) / count(*) FILTER (WHERE NOT is_night)),
       format('CM = 22% x (GMV - refund - discount) + delivery fee - rider - Rs 7 packaging - night store cost (Rs {:,.0f} over {} store-nights)',
              (SELECT sum(store_cost) FROM store_nights), (SELECT count(*) FROM store_nights))
FROM order_economics WHERE is_post_launch;

-- Q7. City with the most negative contribution margin per night order
INSERT INTO answers
SELECT 7, 'City with the most negative CM per night order',
       format('{} (Rs {:.2f} per night order)', arg_min(city, cm_per_order), min(cm_per_order)),
       string_agg(format('{} Rs {:.2f}', city, cm_per_order), '; ' ORDER BY cm_per_order)
FROM (
    SELECT oe.city,
           (sum(oe.net_revenue - oe.rider_cost - oe.packaging_cost) - max(sc.store_cost)) / count(*) AS cm_per_order
    FROM order_economics oe
    JOIN (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY 1) sc USING (city)
    WHERE oe.is_night
    GROUP BY oe.city
);

-- Q8. Night repeat rate: of customers with >= 1 night order since launch, % with >= 2
INSERT INTO answers
SELECT 8, 'Night repeat rate since launch',
       format('{:.2f}%', 100.0 * count(*) FILTER (WHERE n >= 2) / count(*)),
       format('{:,} of {:,} night customers placed 2+ night orders', count(*) FILTER (WHERE n >= 2), count(*))
FROM (SELECT customer_id, count(*) AS n FROM orders_clean
      WHERE is_delivered AND is_post_launch AND is_night GROUP BY 1);

-- Q9. Refund rate (refunded GMV as % of GMV), night vs day since launch
INSERT INTO answers
SELECT 9, 'Refund rate (refunded GMV / GMV) since launch, night vs day',
       format('Night {:.2f}%; Day {:.2f}%',
              100.0 * sum(refund_amount) FILTER (WHERE is_night) / sum(gmv) FILTER (WHERE is_night),
              100.0 * sum(refund_amount) FILTER (WHERE NOT is_night) / sum(gmv) FILTER (WHERE NOT is_night)),
       'refunds counted in the hour of the ORIGINAL order (refund rows are logged 6 h later)'
FROM orders_clean WHERE is_delivered AND is_post_launch;

-- Q10. Duplicate order rows removed
INSERT INTO answers
SELECT 10, 'Duplicate order rows removed',
       format('{:,}', (SELECT count(*) FROM s3) - (SELECT count(*) FROM s4)),
       format('{:,} exact copies + {:,} same-system copies differing only in city spelling + {:,} same order in app and legacy_pos (UTC vs IST). Counted after removing test orders; {:,} if duplicated test rows are counted too',
              (SELECT sum(n - 1) FROM dup_profile WHERE n_systems = 1 AND n_raw_versions = 1),
              (SELECT sum(n - 1) FROM dup_profile WHERE n_systems = 1 AND n_raw_versions > 1),
              (SELECT sum(n - 1) FROM dup_profile WHERE n_systems = 2),
              (SELECT count(*) - count(DISTINCT order_id) FROM raw_orders));

-- Q11. Raw rows with timestamps in UTC
INSERT INTO answers
SELECT 11, 'Raw rows with UTC timestamps',
       format('{:,}', count(*) FILTER (WHERE created_at LIKE '%Z')),
       format('all from source_system = legacy_pos ({:,} legacy_pos rows); {:,} of them remain after removing test orders',
              count(*) FILTER (WHERE source_system = 'legacy_pos'),
              (SELECT count(*) FROM s3 WHERE was_utc))
FROM raw_orders;

-- Q12. Experiment: night orders per assigned user since launch, by group, and % lift
INSERT INTO answers
SELECT 12, 'Night orders per assigned user since launch, free delivery vs control, % lift',
       format('Free delivery {:.4f}; Control {:.4f}; lift {:+.2f}%',
              avg(night_orders) FILTER (WHERE experiment_group = 'free_delivery'),
              avg(night_orders) FILTER (WHERE experiment_group = 'control'),
              100.0 * (avg(night_orders) FILTER (WHERE experiment_group = 'free_delivery')
                       / avg(night_orders) FILTER (WHERE experiment_group = 'control') - 1)),
       format('all {:,} assigned users (zeros included); {:,} vs {:,} users; 95% CI and tests in outputs/experiment.md',
              count(*), count(*) FILTER (WHERE experiment_group = 'free_delivery'),
              count(*) FILTER (WHERE experiment_group = 'control'))
FROM exp_customers;
