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

**Answer: no, night orders are not margin-positive.** After all costs, a night order loses **₹24.36**, while a day order earns **+₹94.88**. Over the 8 weeks since launch, nights lost **₹7.15 lakh** (about ₹89k a week). Over the same weeks, day orders earned ₹1.37 crore.

### How the margin is built
For every delivered order:

| Step | Formula | Source |
|---|---|---|
| Net GMV | GMV − refund on that order | orders (refunds attached in M1) |
| Goods margin | 22% × (net GMV − discount) | cost sheet: `gross_margin_on_goods` |
| **Net revenue** | goods margin + delivery fee | cost sheet note |
| − Rider cost | ₹58 (00-04), ₹42 (22-24), ₹34 (06-22) | `cost_rider_by_hour.csv` |
| − Packaging | ₹7 | cost sheet |
| − Night store cost | ₹2,300 ÷ delivered orders in **that store-night** (night orders only) | cost sheet: "spread over that store-night's orders" |
| **= Contribution margin** | | |

**Assumptions:**
- **Store-nights:** there are 16 night-enabled stores × 56 nights = **896 store-nights, ₹20.61 lakh** in total. Every store-night had orders (minimum 10), so the cost allocated to orders equals the cost paid exactly. A check in the SQL enforces this.
- **Day orders carry no store cost.** The cost sheet gives only the *incremental* night store cost. Day store costs are fixed, and they're the same whether or not nights run.
- **Cancelled orders** carry no revenue and no cost.
- **Refunds** reverse part of the sale. A harsher alternative, where the refunded cash is lost in full, is shown below as a sensitivity check.
- **Period:** post-launch weeks only (28 Sep - 22 Nov), so night and day are compared over the same weeks. Day margin before launch was the same (₹88-96 per order by band), so launching nights didn't change day economics per order.

### By hour band (₹ per delivered order, post-launch)

| Hour band | Orders | AOV | Net revenue | Rider | Packaging | Night store | **CM / order** | CM total | CM % of GMV |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Night 00-04** | 29,343 | 475.08 | 110.87 | 58.00 | 7.00 | 70.23 | **−24.36** | −7,14,893 | −5.1% |
| Morning 06-12 | 30,545 | 573.51 | 136.25 | 34.00 | 7.00 | 0 | **95.25** | 29,09,277 | 16.6% |
| Afternoon 12-17 | 39,435 | 579.37 | 137.58 | 34.00 | 7.00 | 0 | **96.58** | 38,08,676 | 16.7% |
| Evening 17-22 | 59,747 | 573.48 | 136.34 | 34.00 | 7.00 | 0 | **95.34** | 56,96,427 | 16.6% |
| Late 22-24 | 14,656 | 575.48 | 136.68 | 42.00 | 7.00 | 0 | **87.68** | 12,85,102 | 15.2% |
| All day 06-24 | 144,383 | 575.30 | 136.69 | 34.81 | 7.00 | 0 | **94.88** | 1,36,99,482 | 16.5% |

![Margin build-up, night vs day](figures/m2_margin_buildup.svg)

### Why nights lose money
1. **The store cost is the deciding cost.** Before store cost, a night order still earns **+₹45.87**. Nights bring in ₹13.46 lakh of that, against ₹20.61 lakh of store cost.
2. **Night baskets are smaller and dearer to deliver.** Night AOV is ₹475, against ₹575 by day (17% lower). The rider cost is ₹58 at night against ₹34 by day.
3. **Volume per store is too low.** The average store-night has **32.7** delivered orders. Break-even is **50** at today's fee mix: 39 if every customer paid the ₹25 night fee, 67 if delivery were free for everyone. Only **11.3%** of the 896 store-nights covered their ₹2,300.

![Orders per store-night vs break-even](figures/m2_breakeven_city.svg)

### By city (night, post-launch)

| City | Night orders | Orders / store-night | Store cost / order | **Night CM / order** | Night CM total | % store-nights profitable | Day CM / order |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bengaluru | 10,070 | 45.0 | 51.16 | **−4.69** | −47,253 | 33.5% | 94.67 |
| Mumbai | 8,973 | 40.1 | 57.42 | **−12.34** | −1,10,718 | 11.2% | 94.83 |
| Gurugram | 5,239 | 23.4 | 98.34 | **−53.49** | −2,80,222 | 0.0% | 95.35 |
| Hyderabad | 5,061 | 22.6 | 101.80 | **−54.67** | −2,76,700 | 0.4% | 94.91 |

Day margins are identical across cities, at about ₹95. The whole difference at night comes from **volume**: Gurugram and Hyderabad get half the night orders per store that Bengaluru and Mumbai do, so each order carries twice the store cost. Gurugram and Hyderabad account for **78%** of the night loss.

### By experiment group (night)

| Group | Night orders | Delivery fee | Net revenue / order | **CM / order** | CM total |
|---|---:|---:|---:|---:|---:|
| Control (₹25 fee) | 13,589 | 25.00 | 124.13 | **−11.17** | −1,51,791 |
| Free delivery (₹0) | 15,754 | 0.00 | 99.43 | **−35.74** | −5,63,102 |

The fee waiver costs ₹25 on every free-delivery night order, so the free-delivery group causes **79%** of the night loss. With the fee charged, the high-volume cities break even: **Bengaluru +₹7.57** and **Mumbai +₹1.33** per order for control customers. Gurugram and Hyderabad lose about ₹40 per order even with the fee. Whether the free-delivery group's extra orders are worth the ₹25 is the experiment question in M4.

![Night CM by city and group](figures/m2_night_cm_city_group.svg)

### Over time
Weekly night orders slipped from 3,946 in launch week to about 3,540, so orders per store-night fell from 35.2 to 31.6. Store cost per order rose from ₹65 to ₹73, and night CM worsened from −₹21 to −₹25 per order. **The trend is not moving towards break-even.**

### Robustness
- **Refund costing:** if a refund is treated as cash lost in full instead of a reversed sale, night CM falls to −₹34.44 and day CM to +₹86.76. **The conclusion doesn't change.**
- **Allocation method:** spreading store cost per store-night (the cost sheet's rule) or as one pool over all night orders gives the same total, −₹7.15 lakh. Only the per-order split across stores changes.
- **Independent rebuild:** a separate pandas script reproduces night CM −₹24.36, day CM +₹94.88, break-even 50.1, and every city and group figure.

### Service quality at night (context for M4)
Night orders are **more often on time** (80.3% against 66.6% by day), probably because roads are empty. They are also **more often refunded** (4.62% against 2.99%).

Query: [`sql/02_unit_economics.sql`](../sql/02_unit_economics.sql) · all tables: [`outputs/unit_economics.md`](../outputs/unit_economics.md) · charts: [`src/charts_unit_economics.py`](../src/charts_unit_economics.py)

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
