-- =====================================================================
-- 01_clean.sql  ·  Zippto Night Owl  ·  Data cleaning (requirement M1)
-- Engine: DuckDB. Run with:  python src/run_pipeline.py
-- Every step logs its row count into dq_log so the report can show
-- "before -> after" for each issue.
-- =====================================================================

-- ---------- 0. Load raw files exactly as given (all text, no guessing) ----------
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/raw/orders.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE customers  AS SELECT * FROM read_csv('data/raw/customers.csv',  header = true);
CREATE OR REPLACE TABLE stores     AS SELECT * FROM read_csv('data/raw/stores.csv',     header = true);
CREATE OR REPLACE TABLE riders     AS SELECT * FROM read_csv('data/raw/riders.csv',     header = true);
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv', header = true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv', header = true);

CREATE OR REPLACE TABLE dq_log (
    step        INTEGER,
    issue       VARCHAR,
    rows_affected BIGINT,
    fix         VARCHAR,
    rows_before BIGINT,
    rows_after  BIGINT
);

-- ---------- 1. Test orders ----------
-- Three markers agree exactly: is_test = True, customer C_TEST_QA, order_id starting with 'T'.
-- We use all three (OR) so a test row missing one flag is still caught.
CREATE OR REPLACE TABLE s1 AS
SELECT * FROM raw_orders
WHERE NOT (is_test = 'True' OR customer_id = 'C_TEST_QA' OR order_id LIKE 'T%');

INSERT INTO dq_log
SELECT 1, 'Test orders (is_test flag, customer C_TEST_QA, T-prefixed IDs, GMV = 1)',
       (SELECT count(*) FROM raw_orders) - (SELECT count(*) FROM s1),
       'Removed',
       (SELECT count(*) FROM raw_orders), (SELECT count(*) FROM s1);

-- ---------- 2. City spellings ----------
-- 13 spellings -> 4 cities. Mapping is explicit (no fuzzy matching) so it is auditable.
-- Two raw values also carry a trailing space ('bengaluru ', 'hyderabad '), so we trim first.
CREATE OR REPLACE TABLE city_map (raw_city VARCHAR, city VARCHAR);
INSERT INTO city_map VALUES
  ('Bengaluru','Bengaluru'), ('bengaluru','Bengaluru'), ('Bangalore','Bengaluru'), ('BLR','Bengaluru'),
  ('Mumbai','Mumbai'),       ('mumbai','Mumbai'),       ('Bombay','Mumbai'),
  ('Gurugram','Gurugram'),   ('gurugram','Gurugram'),   ('Gurgaon','Gurugram'),
  ('Hyderabad','Hyderabad'), ('hyderabad','Hyderabad'), ('Hyd','Hyderabad');

CREATE OR REPLACE TABLE s2 AS
SELECT s1.* REPLACE (m.city AS city), s1.city AS city_raw
FROM s1 LEFT JOIN city_map m ON trim(s1.city) = m.raw_city;

INSERT INTO dq_log
SELECT 2, 'City spelled 13 ways (Bombay, mumbai, BLR, Bangalore, Gurgaon, Hyd ...), incl. trailing spaces on "bengaluru " and "hyderabad "',
       (SELECT count(*) FROM s2 WHERE city_raw <> city),
       'Trimmed spaces, then mapped to 4 standard names: Bengaluru, Mumbai, Gurugram, Hyderabad',
       (SELECT count(*) FROM s1), (SELECT count(*) FROM s2);

-- ---------- 3. UTC and IST mixed ----------
-- legacy_pos rows are UTC ISO strings ending in 'Z' ("2026-08-24T13:17:47Z").
-- app rows are IST with no zone ("2026-11-10 18:02:19").
-- We convert by the string format (the 'Z'), not by source_system, so it is right even
-- if a system ever changes format. UTC -> IST = +5h30m.
-- This must happen BEFORE de-duplication: the same order appears in both systems with
-- its time in different zones, so the copies only match once both are in IST.
CREATE OR REPLACE TABLE s3 AS
SELECT *,
       CASE WHEN created_at LIKE '%Z'
            THEN CAST(replace(replace(created_at, 'T', ' '), 'Z', '') AS TIMESTAMP) + INTERVAL 330 MINUTE
            ELSE CAST(created_at AS TIMESTAMP)
       END AS ts_ist,
       created_at LIKE '%Z' AS was_utc
FROM s2;

INSERT INTO dq_log
SELECT 3, 'Timestamps: legacy_pos in UTC (ends in Z), app in IST',
       (SELECT count(*) FROM s3 WHERE was_utc),
       'Converted UTC rows to IST (+5:30) before any date/hour logic',
       (SELECT count(*) FROM s2), (SELECT count(*) FROM s3);

-- ---------- 4. Duplicates ----------
-- (a) exact copies inside one system, (b) copies inside one system whose city spelling differs,
-- (c) the same order logged in BOTH systems (UTC vs IST time).
-- After steps 2-3 every duplicated order_id has identical values in every business field,
-- so we keep one row per order_id: the app copy first (primary system), then earliest load.
CREATE OR REPLACE TABLE dup_profile AS
SELECT order_id,
       count(*)                                                     AS n,
       count(DISTINCT source_system)                                AS n_systems,
       -- distinct raw rows: 1 = byte-for-byte copies; 2 = copies that differ (e.g. city spelling)
       count(DISTINCT (created_at, city_raw, customer_id, store_id, rider_id, status, gmv, discount,
                       delivery_fee, promo_code, promised_minutes, delivered_minutes)) AS n_raw_versions
FROM s3 GROUP BY order_id HAVING count(*) > 1;

-- after normalising, do the copies still disagree on anything that matters? (expect 0)
CREATE OR REPLACE TABLE dup_conflicts AS
SELECT order_id FROM s3 WHERE order_id IN (SELECT order_id FROM dup_profile)
GROUP BY order_id
HAVING count(DISTINCT (ts_ist, city, customer_id, store_id, status, gmv, discount, delivery_fee,
                       coalesce(delivered_minutes, ''))) > 1;

CREATE OR REPLACE TABLE s4 AS
SELECT * EXCLUDE (rn) FROM (
    SELECT *, row_number() OVER (
        PARTITION BY order_id
        ORDER BY CASE source_system WHEN 'app' THEN 0 ELSE 1 END, created_at
    ) AS rn
    FROM s3
) WHERE rn = 1;

INSERT INTO dq_log
SELECT 4, 'Duplicates (a): exact copies within one system',
       (SELECT coalesce(sum(n - 1), 0) FROM dup_profile WHERE n_systems = 1 AND n_raw_versions = 1),
       'Kept one row per order_id',
       (SELECT count(*) FROM s3), NULL;
INSERT INTO dq_log
SELECT 4, 'Duplicates (b): same order twice in one system, only the city spelling differs',
       (SELECT coalesce(sum(n - 1), 0) FROM dup_profile WHERE n_systems = 1 AND n_raw_versions > 1),
       'Kept one row per order_id (identical after city fix)',
       NULL, NULL;
INSERT INTO dq_log
SELECT 4, 'Duplicates (c): same order in app AND legacy_pos, UTC vs IST time (a plain drop_duplicates misses (b) and (c))',
       (SELECT coalesce(sum(n - 1), 0) FROM dup_profile WHERE n_systems = 2),
       'Matched on order_id after steps 2-3; kept the app copy',
       NULL, (SELECT count(*) FROM s4);

-- ---------- 5. Refunds as negative rows ----------
-- REFUNDED rows: order_id = '<original>-R', negative GMV (20%-100% of the original),
-- timestamped exactly 6 hours after the original order.
-- If left in place they (i) look like extra orders, (ii) land in the wrong hour band
-- (an 8 PM order refunded at 2 AM looks like a night order, even before night launch).
-- Fix: move them to a refunds table and attach the amount to the ORIGINAL order.
CREATE OR REPLACE TABLE refunds AS
SELECT replace(order_id, '-R', '') AS order_id,
       -CAST(gmv AS DOUBLE)        AS refund_amount,
       ts_ist                      AS refund_ts_ist
FROM s4 WHERE status = 'REFUNDED';

CREATE OR REPLACE TABLE s5 AS
SELECT * FROM s4 WHERE status <> 'REFUNDED';

INSERT INTO dq_log
SELECT 5, 'Refunds stored as separate negative-GMV rows (order_id + "-R", 6h after the order)',
       (SELECT count(*) FROM refunds),
       'Removed as rows; refund amount attached to the original order (net_gmv = gmv - refund)',
       (SELECT count(*) FROM s4), (SELECT count(*) FROM s5);

-- ---------- 6. Final clean orders table ----------
-- One row per real order. Cancelled orders stay (needed for conversion/cancel-rate questions)
-- but are flagged; revenue and on-time metrics use delivered orders only.
CREATE OR REPLACE TABLE orders_clean AS
SELECT
    o.order_id, o.customer_id, o.store_id, o.rider_id, o.city,
    o.ts_ist,
    CAST(o.ts_ist AS DATE)                                  AS order_date,
    hour(o.ts_ist)                                          AS order_hour,
    CASE WHEN hour(o.ts_ist) < 4  THEN '1 Night (00-04)'
         WHEN hour(o.ts_ist) < 12 THEN '2 Morning (06-12)'
         WHEN hour(o.ts_ist) < 17 THEN '3 Afternoon (12-17)'
         WHEN hour(o.ts_ist) < 22 THEN '4 Evening (17-22)'
         ELSE                          '5 Late (22-24)' END AS hour_band,
    hour(o.ts_ist) < 4                                      AS is_night,
    -- week 1 starts Mon 3 Aug 2026; night launch = Mon 28 Sep 2026 = week 9
    CAST(floor(datediff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) / 7) + 1 AS INTEGER) AS week_num,
    CAST(o.ts_ist AS DATE) >= DATE '2026-09-28'             AS is_post_launch,
    o.status,
    o.status = 'DELIVERED'                                  AS is_delivered,
    r.order_id IS NOT NULL                                  AS is_refunded,
    CAST(o.gmv AS DOUBLE)                                   AS gmv,
    CAST(o.discount AS DOUBLE)                              AS discount,
    CAST(o.delivery_fee AS DOUBLE)                          AS delivery_fee,
    coalesce(r.refund_amount, 0)                            AS refund_amount,
    CAST(o.gmv AS DOUBLE) - coalesce(r.refund_amount, 0)    AS net_gmv,
    o.promo_code,
    CAST(o.promised_minutes AS INTEGER)                     AS promised_minutes,
    CAST(o.delivered_minutes AS DOUBLE)                     AS delivered_minutes,
    CASE WHEN o.status = 'DELIVERED'
         THEN CAST(o.delivered_minutes AS DOUBLE) <= CAST(o.promised_minutes AS INTEGER) END AS on_time,
    e.experiment_group,
    o.source_system, o.was_utc, o.city_raw
FROM s5 o
LEFT JOIN refunds    r USING (order_id)
LEFT JOIN experiment e USING (customer_id);

INSERT INTO dq_log
SELECT 6, 'Final: one row per real order (delivered + cancelled), refunds attached',
       NULL, 'orders_clean',
       (SELECT count(*) FROM raw_orders), (SELECT count(*) FROM orders_clean);

-- ---------- 7. Integrity checks (should all be 0) ----------
CREATE OR REPLACE TABLE integrity_checks AS
SELECT 'orders with unknown city after mapping' AS check_name, count(*) AS violations FROM orders_clean WHERE city IS NULL
UNION ALL SELECT 'duplicate order_id after cleaning', count(*) - count(DISTINCT order_id) FROM orders_clean
UNION ALL SELECT 'duplicate copies that disagree after normalising', count(*) FROM dup_conflicts
UNION ALL SELECT 'delivered orders at 04:00-06:00 (outside service hours)', count(*) FROM orders_clean WHERE order_hour IN (4, 5)
UNION ALL SELECT 'refunds with no matching original order', count(*) FROM refunds r WHERE r.order_id NOT IN (SELECT order_id FROM orders_clean)
UNION ALL SELECT 'refunds larger than the order GMV', count(*) FROM orders_clean WHERE refund_amount > gmv + 0.01
UNION ALL SELECT 'order city differs from its store city', count(*) FROM orders_clean o JOIN stores s USING (store_id) WHERE o.city <> s.city
UNION ALL SELECT 'orders whose customer is not in customers.csv', count(*) FROM orders_clean o LEFT JOIN customers c USING (customer_id) WHERE c.customer_id IS NULL
UNION ALL SELECT 'orders with no experiment group', count(*) FROM orders_clean WHERE experiment_group IS NULL
UNION ALL SELECT 'night orders before launch (28 Sep)', count(*) FROM orders_clean WHERE is_night AND NOT is_post_launch
UNION ALL SELECT 'night orders at stores not night-enabled', count(*) FROM orders_clean o JOIN stores s USING (store_id) WHERE o.is_night AND NOT s.night_enabled
UNION ALL SELECT 'delivered orders missing delivered_minutes', count(*) FROM orders_clean WHERE is_delivered AND delivered_minutes IS NULL
UNION ALL SELECT 'orders before customer signup', count(*) FROM orders_clean o JOIN customers c USING (customer_id) WHERE o.order_date < c.signup_date
UNION ALL SELECT 'orders outside 3 Aug - 22 Nov 2026', count(*) FROM orders_clean WHERE order_date NOT BETWEEN DATE '2026-08-03' AND DATE '2026-11-22';
