# Zippto Night Owl: are late-night orders making or losing money?

**Author:** Shubham Meena · India AI Open, Round 2 · Data Analyst (Gen AI), Build
**Repo:** https://github.com/Shubham9653830781/zippto-night-owl · **Dashboard:** _link to come_

> Working draft. Sections are filled in as each part of the analysis is completed; the final version is exported to PDF.

## Contents
1. CFO memo (one page)
2. Data and definitions
3. M1 · Data quality
4. M2 · Unit economics
5. M3 · The 12 business questions
6. M4 · Free-delivery experiment
7. M5 · Dashboard
8. M7 · AI judgment
9. Bonus analyses
10. Appendix: how to reproduce

---

## 1. CFO memo
_To be written after M2 and M4._

---

## 2. Data and definitions

- **Period:** Mon 3 Aug to Sun 22 Nov 2026 (16 weeks). Night service and experiment start Mon 28 Sep (week 9): weeks 1-8 are pre-launch, weeks 9-16 post-launch.
- **Time zone:** all times IST. `legacy_pos` UTC timestamps are converted (+5:30).
- **Night:** orders placed 00:00-03:59 IST. Day service runs 06:00-24:00; there are no orders 04:00-06:00.
- **Hour bands:** Night 00-04 · Morning 06-12 · Afternoon 12-17 · Evening 17-22 · Late 22-24.
- **Order base:** delivered orders for revenue, AOV, margin and on-time. Cancelled orders are kept and flagged.
- **Refunds:** attached to the original order (`net_gmv = gmv − refund`) and counted in the original order's hour.
- **On time:** `delivered_minutes ≤ promised_minutes`.

---

## 3. M1 · Data quality

340,249 raw rows → **325,642 real orders** (316,981 delivered, 8,661 cancelled; 10,005 delivered orders carry a partial or full refund).

| # | Issue | Rows affected | Fix | Rows before → after |
|---|---|---:|---|---|
| 1 | Test orders: `is_test`, customer `C_TEST_QA`, `T`-prefixed IDs, GMV ₹1 | 917 | Removed (any of the three markers) | 340,249 → 339,332 |
| 2 | City in 13 spellings (Bombay, mumbai, BLR, Bangalore, Gurgaon, Hyd, …), two with a trailing space | 102,084 | Trim, then explicit map to 4 cities | 339,332 → 339,332 |
| 3 | Mixed time zones: `legacy_pos` in UTC (`…Z`), `app` in IST | 101,970 | Convert UTC → IST (+5:30) **before** any hour logic or de-dup | 339,332 → 339,332 |
| 4a | Duplicates: exact copies within one system | 1,127 | One row per `order_id` | 339,332 → |
| 4b | Duplicates: same system, only city spelling differs | 1,015 | One row per `order_id` | |
| 4c | Duplicates: same order in both systems, UTC vs IST | 1,543 | Matched on `order_id` after steps 2-3; kept the `app` copy | → 335,647 |
| 5 | Refunds as negative rows (`<id>-R`, 20-100% of GMV, logged exactly 6 h after the order) | 10,005 | Moved to a refunds table; amount attached to the original order and its hour | 335,647 → 325,642 |
| 6 | Blank `delivered_minutes` | 18,921 raw rows | None needed: the blanks are exactly the refund and cancelled rows | — |

**Why the order of steps matters.** Copies of type 4b and 4c don't look identical until city names and time zones are fixed, so a plain full-row de-dup removes only 1,127 of the 3,685 duplicates. After normalising, every set of copies agrees on all business fields, so the choice of copy doesn't change any number.

**Why refunds had to move.** Because refund rows are logged 6 hours after the order, an 8 PM order refunded at 2 AM appears as a night order. Left in place, this creates 1,461 "night orders" before night service launched and orders at day-only stores.

**Integrity checks after cleaning (all 0):**
- unknown city
- duplicate `order_id`
- copies that disagree after normalising
- orders 04:00-06:00
- unmatched refunds
- refund larger than GMV
- order city ≠ store city
- unknown customer
- missing experiment group
- night orders before launch
- night orders at day-only stores
- delivered order with no delivery time
- order before signup
- order outside the period

**Independent check:** a separate pandas rebuild reproduces the row count, delivered count, night orders, GMV (₹179,631,206.20) and refund total (₹3,374,553.45) exactly.

Query: [`sql/01_clean.sql`](../sql/01_clean.sql) · generated table: [`outputs/data_quality.md`](../outputs/data_quality.md)

---

## 4. M2 · Unit economics
_Day 2._

## 5. M3 · The 12 business questions
_Answer table: question · answer · query file._

## 6. M4 · Free-delivery experiment
_Day 3._

## 7. M5 · Dashboard
_Day 4._

## 8. M7 · AI judgment
See [`AI_LOG.md`](../AI_LOG.md); summarised here at the end.

## 9. Bonus analyses
_Day 5._

## 10. Appendix: reproduce
```bash
pip install -r requirements.txt
python src/download_data.py
python src/run_pipeline.py
```
