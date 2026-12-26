# Zippto Night Owl: are late-night orders making or losing money?

**Author:** Shubham Meena · India AI Open, Round 2 · Data Analyst (Gen AI), Build
**Repo:** https://github.com/Shubham9653830781/zippto-night-owl · **Dashboard:** https://zippto-night-owl-sm9653.streamlit.app

> Final version, 26 Dec 2026. Every number in this report is produced by the code in the repo; a fresh rebuild from the raw data reproduces all outputs exactly.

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

**To:** CFO, Zippto · **From:** Shubham Meena, Data Analyst · **Re:** Night service (00:00-04:00) after 8 weeks · **Date:** 26 Dec 2026

**Decision.** End free night delivery now, and test fewer night stores before expanding nights. Night orders lose money: **−₹24.36 per order, −₹7.15 lakh over the first 8 weeks**, while day orders earn +₹94.88. Free night delivery makes it worse. Nights can still pay for themselves, but only with the fee back and fewer night stores.

**Evidence 1: the cost is the store, not the customer.** Each night order earns ₹45.87 before store cost. The fixed ₹2,300 per store-night then costs ₹70.23 per order, because a store gets only **32.7 orders a night against 50.1 needed to break even**. Gurugram and Hyderabad are the worst at about 21 orders per store-night. Bengaluru already clears break-even when customers pay the fee. Night deliveries are faster than day ones (80% vs 67% on time) and customers come back (86% repeat), so the problem is cost per order, not demand or service.

**Evidence 2: free delivery buys orders at a loss (randomised test, 42,000 customers).** Free delivery raised night orders by 14.85% per customer. Margin still fell by **₹7.75 per customer** (95% CI −₹13.93 to −₹1.57), counting any small rise in day orders. Each extra order cost ₹168 in waived fees and earned only ₹59. The lift faded week by week from +37% to about 0% by week 16. Night users don't order more by day either.

**Evidence 3: it is not fixing itself.** If nothing changes, night orders level off at about 3,540 a week. That is −₹93,000 a week, or **−₹3.7 lakh over the next 4 weeks**. Break-even would need about 5,540 orders a week.

**Recommendations**
1. **End free night delivery now and charge the ₹25 fee to everyone.** Saves about ₹1.5 lakh per 4 weeks compared with today. Low risk: the extra orders it bought have already faded away.
2. **Run a 4-week pilot with fewer night stores in Gurugram and Hyderabad (4 → 2 per city), and later Mumbai.** With the fee and 2 stores per city, night would earn about **+₹4.2 lakh per 8 weeks**, if 90% of orders are kept. Set a go/no-go rule: at least 39 orders per store-night and on-time of at least 75%. Compare against cities still on 4 stores.
3. **Keep Bengaluru's night stores as they are.** With the fee they make money (42.6 orders a night against 39.1 needed).

**Risks and what could make this wrong**
- The store-consolidation saving assumes 90% of orders are kept at the same rider cost. Longer trips could raise rider cost, which is why it starts as a pilot.
- This is only 8 weeks of data. Store and rider costs are the brief's planning figures, not actual costs.
- Refunds run higher at night (2.72% vs 1.81% of GMV) and should be watched.
- Fallback if the pilot misses its gate: close night service in Gurugram and Hyderabad and keep Bengaluru and Mumbai. With the fee, that is roughly break-even (+₹16,000 over 8 weeks).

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

The fee waiver costs ₹25 on every free-delivery night order, so the free-delivery group accounts for **79%** of the night loss. With the fee charged, the high-volume cities break even: **Bengaluru +₹7.57** and **Mumbai +₹1.33** per order for control customers. Gurugram and Hyderabad lose about ₹40 per order even with the fee. Whether the free-delivery group's extra orders are worth the ₹25 is the experiment question in M4.

![Night CM by city and group](figures/m2_night_cm_city_group.svg)

### Over time
Weekly night orders slipped from 3,946 in launch week to about 3,540, so orders per store-night fell from 35.2 to 31.6. Store cost per order rose from ₹65 to ₹73, and night CM worsened from −₹21 to −₹25 per order. **The trend is not moving towards break-even.**

### Robustness
- **Refund costing:** if a refund is treated as cash lost in full instead of a reversed sale, night CM falls to −₹34.44 and day CM to +₹86.76. **The conclusion doesn't change.**
- **Allocation method:** spreading store cost per store-night (the cost sheet's rule) or as one pool over all night orders gives the same total, −₹7.15 lakh. Only the per-order split across stores changes.
- **Independent rebuild:** a separate pandas script reproduces night CM −₹24.36, day CM +₹94.88, break-even 50.1, and every city and group figure.

### Service quality at night (context for M4)
Night orders are **more often on time** (80.3% against 66.6% by day), probably because roads are empty. They are also **more often refunded**: 4.62% of night orders against 2.99% of day orders (by value, 2.72% of night GMV against 1.81%, as in Q9).

Query: [`sql/02_unit_economics.sql`](../sql/02_unit_economics.sql) · all tables: [`outputs/unit_economics.md`](../outputs/unit_economics.md) · charts: [`src/charts_unit_economics.py`](../src/charts_unit_economics.py)

---

## 5. M3 · The 12 business questions

Definitions from the brief:
- **Night** = orders placed 00:00-04:00 IST
- **Since launch** = on or after 28 Sep 2026 00:00 IST
- Delivered orders after cleaning
- Refunds counted with their original order

Each answer has its own query in [`sql/04_questions.sql`](../sql/04_questions.sql), and the generated table is [`outputs/answers.md`](../outputs/answers.md). Every answer was re-computed independently in pandas and matches.

| # | Question | Answer | Notes |
|---:|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** | 340,249 raw rows → 325,642 real orders, of which 8,661 cancelled |
| 2 | Net GMV (GMV − refunds) by city since launch, ranked | **1. Bengaluru ₹3,21,23,771.74 · 2. Mumbai ₹2,91,64,027.49 · 3. Gurugram ₹1,70,17,372.66 · 4. Hyderabad ₹1,68,15,852.52** | Delivered orders since launch |
| 3 | Share of orders since launch that are night orders | **16.89%** | 29,343 of 173,726 delivered orders (17.12% if cancelled orders are counted) |
| 4 | AOV, night vs day, since launch | **Night ₹475.08 · Day ₹575.30** | GMV before refunds and discounts |
| 5 | On-time %, night vs day, since launch | **Night 80.31% · Day 66.58%** | Delivered within the promised minutes |
| 6 | Contribution margin per order, night vs day, since launch | **Night −₹24.36 · Day +₹94.88** | Store cost covers all 896 store-nights (₹20,60,800); every store-night had at least 10 orders, so all of it is charged to orders |
| 7 | City with the most negative CM per night order | **Hyderabad (−₹54.67)** | Then Gurugram −₹53.49, Mumbai −₹12.34, Bengaluru −₹4.69 |
| 8 | Night repeat rate since launch | **85.72%** | 7,687 of 8,968 night customers placed 2+ night orders |
| 9 | Refund rate (refunded GMV / GMV), night vs day, since launch | **Night 2.72% · Day 1.81%** | Refunds counted in the hour of the original order (refund rows are logged 6 h later) |
| 10 | Duplicate order rows removed | **3,685** | 1,127 exact + 1,015 differing only in city spelling + 1,543 cross-system (UTC vs IST). 3,702 if duplicated test rows are also counted |
| 11 | Raw rows with UTC timestamps | **102,224** | All `legacy_pos` rows; 101,970 remain after removing test orders |
| 12 | Night orders per assigned user since launch, and % lift | **Free delivery 0.7467 · Control 0.6501 · lift +14.85%** | All 42,000 assigned users, zeros included; 95% CI +0.067 to +0.126 orders per user (section 6) |

---

## 6. M4 · Free-delivery experiment

**Answer: free delivery makes existing night customers order more often, but it doesn't bring new ones, the effect fades to zero within 8 weeks, and it loses money.** Each extra night order it generated cost **₹168** in waived fees, and one night order earns about **₹59** before store cost. Per customer over the 8 weeks, total margin is **₹7.75 lower** in the free-delivery group (95% CI −₹13.93 to −₹1.57, p = 0.014).

### Design
- **Unit:** customer. All 42,000 customers were assigned on 28 Sep 2026, the night launch day: 21,098 to free delivery (₹0 night fee) and 20,902 to control (₹25 night fee). The day fee is ₹15 for both. The data shows the fees were applied exactly as designed.
- **Analysis:** intention-to-treat. Every assigned customer counts, including those who never ordered, so neither group can "select" its better customers. This also measures what the business would get by offering free delivery to everyone.
- **Periods:** weeks 1-8 (before) are used to check balance; weeks 9-16 (during) are used to measure effects.
- **Tests:**
  - Two-proportion z-test for conversion
  - Welch t-test for per-customer means
  - Delta method for AOV, because AOV is a ratio of sums and a customer's orders aren't independent
  - Holm correction across the 4 primary metrics
  - A regression adjusted for pre-period orders and city, as a robustness check

### 1. Was the randomisation sound?

| Check | Control | Free delivery | Std. diff | p |
|---|---:|---:|---:|---:|
| Customers (sample ratio, expected 50/50) | 20,902 | 21,098 | — | 0.339 |
| Orders in weeks 1-8 | 3.414 | 3.408 | −0.002 | 0.826 |
| GMV in weeks 1-8 (₹) | 1,972.91 | 1,961.78 | −0.006 | 0.534 |
| Active weeks in weeks 1-8 | 2.563 | 2.562 | −0.001 | 0.937 |
| City mix | | | — | 0.493 |
| Tenure at assignment (days) | 256.6 | 253.6 | −0.026 | 0.009 |
| Share who ordered in weeks 1-8 | 85.8% | 86.8% | 0.031 | 0.002 |

There is no sample-ratio mismatch, and pre-period ordering, spend and city mix are balanced. Two small differences are statistically significant because the sample is large (tenure is 3 days shorter, and 1 point more customers had ordered before). Both are far below the usual 0.1 threshold for imbalance. **Adjusting for pre-period behaviour and city leaves every effect unchanged** (table below), so they don't explain the results.

### 2. Effects (weeks 9-16, per customer)

| Metric | Control | Free delivery | Difference (95% CI) | Lift | p (Holm) |
|---|---:|---:|---:|---:|---:|
| **Night conversion** (ordered at night at least once) | 21.2% | 21.5% | +0.4 pts (−0.4 to +1.1) | +1.7% | 0.75 |
| **Night frequency** (night orders per customer) | 0.650 | 0.747 | **+0.097** (+0.067 to +0.126) | **+14.9%** | <0.0001 |
| **Night AOV** (₹ per night order) | 474.54 | 475.54 | +0.99 (−4.21 to +6.19) | +0.2% | 0.75 |
| **Night margin per customer** (₹, before fixed store cost) | 38.44 | 25.71 | **−12.73** (−14.35 to −11.12) | **−33.1%** | <0.0001 |
| Any-order conversion (day or night) | 89.5% | 89.5% | 0.0 pts | 0.0% | 0.89 |
| Night orders per night-active customer | 3.07 | 3.47 | +0.40 (+0.33 to +0.47) | +13.0% | <0.0001 |
| Day orders per customer | 3.421 | 3.454 | +0.033 (−0.026 to +0.091) | +1.0% | 0.28 |
| All orders per customer | 4.071 | 4.201 | +0.129 (+0.064 to +0.195) | +3.2% | 0.0001 |
| **Total margin per customer** (₹, before fixed store cost) | 362.12 | 354.37 | **−7.75** (−13.93 to −1.57) | −2.1% | 0.014 |
| Total margin per customer (₹, M2 allocation) | 316.41 | 301.97 | −14.45 (−20.58 to −8.31) | −4.6% | <0.0001 |
| Night cancellations per customer | 0.027 | 0.033 | +0.006 (+0.003 to +0.010) | +24.2% | 0.0002 |

![Experiment effects with 95% CIs](figures/m4_effects.svg)

**Reading it:**
- **Conversion:** no change. Free delivery didn't make more customers try nights, or order at all.
- **Frequency:** up 15%, all from customers who already order at night (3.07 → 3.47 night orders each).
- **AOV:** unchanged, so baskets didn't grow to make up for the waived fee.
- **Margin:** down. Night margin per customer fell by a third, because a ₹25 fee is waived on *every* night order, not just the extra ones.
- **Day orders:** the change is small and not significant. There's no evidence that free night delivery builds a day habit within 8 weeks.

**Why margin uses "before fixed store cost".** The night store cost is fixed per store-night: stores are open for both groups, and extra orders don't add store cost. So the honest incremental comparison excludes it. The M2 allocation, which spreads store cost per order, gives a larger loss (−₹14.45) and is shown for consistency.

### 3. What free delivery bought (per 1,000 customers, 8 weeks)

| | Value |
|---|---:|
| Extra night orders | +96.6 |
| Extra day orders (not significant) | +32.6 |
| Night fees given up | ₹16,253 |
| **Fee given up per extra night order** | **₹168** |
| Margin of one night order before store cost (control) | ₹59.13 |
| Net change in margin | **−₹7,753** |
| Scaled to the 21,098 free-delivery customers | **−₹1.64 lakh** |

The fee is waived on all ~650 night orders that would have happened anyway, to win ~97 extra. Paying ₹168 for an order worth ₹59 doesn't pay back.

### 4. Novelty: does the effect last?

| Week | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Control, night orders / 100 customers | 7.94 | 7.89 | 8.51 | 7.90 | 8.01 | 8.15 | 8.19 | 8.43 |
| Free delivery | 10.84 | 10.03 | 9.54 | 9.04 | 8.83 | 9.17 | 8.80 | 8.42 |
| **Lift** | **+37%** | +27% | +12% | +14% | +10% | +13% | +7% | **0%** |
| p | <0.0001 | <0.0001 | 0.002 | 0.0004 | 0.011 | 0.002 | 0.062 | 0.994 |

![Weekly night orders by group](figures/m4_novelty.svg)

**There is a clear novelty effect.** The lift is +22% in weeks 9-12 and +7% in weeks 13-16, and it is no longer significant in weeks 15-16. Week 16 shows no effect at all. A treated × week interaction (customer-clustered SEs) confirms the effect shrinks every week: −0.0034 night orders per customer per week (95% CI −0.0043 to −0.0025, p < 0.0001). **The 8-week average (+15%) overstates the long-run lift, which looks close to zero.** The control group's night demand is stable or slowly rising, so nights do have a steady base of fee-paying customers.

### 5. Robustness
- **Pre-period adjustment:** a regression with pre-period orders and city as covariates gives the same effects:
  - night orders +0.097 (unchanged)
  - all orders +0.133
  - total margin −₹7.37 (p = 0.005)
- **By city:** night frequency rises in all 4 cities (+10% to +22%). The margin difference is negative or not significant everywhere (Bengaluru +₹1.35, CI −₹9.08 to +₹11.78), and worst in Hyderabad (−₹23.34, p = 0.002). Free delivery doesn't significantly improve margin in any city.
- **Interference between groups:** both groups share stores and riders. Night on-time is the same in both (80.3% control vs 80.4% free delivery), and day on-time didn't change after launch (66.5% → 66.6%). The extra orders didn't strain capacity.
- **Independent check:** recomputing night orders per customer, conversion and weekly figures directly from the cleaned orders in pandas gives the same values.

### 6. Could this result be wrong?
1. **The 8-week window is short.** Habits could form later. But the trend points the other way: the lift *falls* every week.
2. **A day "habit" might be hidden by noise.** The day-orders effect is +0.033 (not significant). Even at the top of its 95% CI (+0.091 day orders × ₹94.88 margin = **₹8.63**), it's smaller than the ₹12.73 night margin lost per customer, so **even the best case doesn't pay back**.
3. **Small balance differences** (tenure, prior-activity share). The regression adjustment changes nothing.
4. **Multiple testing.** Holm correction was applied, and frequency and margin remain highly significant.
5. **Cost assumptions.** The result rests on the ₹25 fee and the cost sheet. A cheaper night fee (say ₹10) wasn't tested, so its effect is unknown.
6. **Intention-to-treat dilutes per-user effects.** That's deliberate: it's the effect of the *policy* of offering free delivery.

**Conclusion for the decision:** keep charging the ₹25 night fee. Free delivery's lift is temporary, it doesn't recruit new night customers, and it lowers margin per customer.

Code: [`sql/03_experiment.sql`](../sql/03_experiment.sql) (customer tables) · [`src/experiment.py`](../src/experiment.py) (tests, CIs, charts) · all tables: [`outputs/experiment.md`](../outputs/experiment.md)

---

## 7. M5 · Dashboard
**Live link (public, no login): [https://zippto-night-owl-sm9653.streamlit.app](https://zippto-night-owl-sm9653.streamlit.app)** · code: [`app/dashboard.py`](../app/dashboard.py)

> Streamlit's free hosting puts apps to sleep after a period without visitors. If you see a "Zzzz" page, click **Yes, get this app back up!**: the app rebuilds its data from the official dataset and opens in about a minute, with no login.

Built in Streamlit. On first start the live app downloads the official dataset and runs the same pipeline as this report (`src/run_pipeline.py`), so its numbers come from the same SQL.

| The brief asks for | On the dashboard |
|---|---|
| Night vs day trend | **Overview:** weekly line, night vs day, with the launch week marked; switch the metric with one click |
| Filters: city, hour band, week, experiment group | **Sidebar.** Every KPI, chart and table follows them |
| Drill-down | **Drill-down:** city → store → day |
| KPIs: orders, GMV, AOV, margin per order, repeat rate, on-time % | KPI row at the top |
| Why nights lose money | **Night economics:** waterfall from net revenue to margin per order, and orders per store-night vs break-even |
| Experiment | **Experiment:** per-group conversion, frequency and margin, and the weekly novelty line |
| Definitions | **Definitions** tab |

**Check against this report:** the sidebar button *Night orders after launch* shows 29,343 orders, AOV ₹475.08, margin −₹24.36 per order, on-time 80.3%, 32.7 orders per store-night vs a 50.1 break-even. These are the figures in sections 4 and 5. The repeat-rate KPI is computed within the current filter, so in that view it equals Q8 (85.7%).

Tested before publishing:
- an automated app test (no errors, KPIs equal the report),
- a cold start from an empty folder,
- a review of every tab.

---

## 8. M7 · AI judgment
I used AI tools to help write SQL and Python, draft text and suggest checks. Every result in this report was checked by an independent method before I relied on it. The day-by-day record is in [`AI_LOG.md`](../AI_LOG.md).

**How I checked AI output**
1. **Rebuilt it a second way.** The cleaning and all 12 answers were rebuilt separately in pandas and match the DuckDB results exactly.
2. **Built-in integrity checks.** 14 cleaning checks, plus margin and experiment checks (for example, store cost charged to orders equals store cost paid), must all equal 0, or the pipeline fails.
3. **Tested against data the model had not seen.** The forecast models were compared on the last 28 nights before choosing one.
4. **Looked at every chart and dashboard tab.** Wrong titles, overlapping labels and a "−0" label were caught this way.

**Where the AI was wrong, and what it would have cost**

| Mistake | How it was caught | What it would have done to the result |
|---|---|---|
| Removing duplicates by whole row (`drop_duplicates()`) | Grouping by `order_id` showed 3,685 extra rows, not 1,127 | 2,558 duplicates kept, so GMV and night counts too high |
| City mapping missed values with trailing spaces | The "unknown city" check was not 0 | 20,615 orders with no city |
| Share of profitable store-nights estimated from an average | Recomputed store-night by store-night | 7.6% reported instead of the correct 11.3% |
| A chart title stated something false | Read the chart against its data | A misleading message to the CFO |
| A variable name clashed with the statistics library (`C`) | The regression crashed; then a text replace broke a label | Wrong or missing experiment results |
| `%%` in DuckDB format strings | Read the generated table | "22%%" in the answers |
| Decimal number type crashed the dashboard | Error on first run | Dashboard down |
| Policy scenarios scaled by the wrong share (bonus) | "Everyone pays the fee" came out with *more* orders than free delivery, which can't be right | The fee vs free gap overstated by about ₹1 lakh (₹4.05 L instead of ₹3.02 L) |

**My own calls** (decisions that needed business judgement, not code)
- Counting delivered orders as "orders" (Q3: 16.89%, or 17.12% with cancelled orders), and showing both readings.
- Counting duplicates after removing test orders (3,685, or 3,702 before).
- Reading the experiment on all 42,000 assigned customers, not only those who ordered. Counting only those who ordered would have hidden the cost.
- Recommending a pilot rather than store closures, because the consolidation saving rests on an untested assumption.

---

## 9. Bonus analyses
Code: [`src/bonus.py`](../src/bonus.py) · all tables: [`outputs/bonus.md`](../outputs/bonus.md)

### 9.1 Does night usage spill over into day orders?
**Answer: barely. Night orders are extra orders, not a gateway to more day orders.**
- **Experiment (causal).** Free night delivery moved day margin by +₹5.37 per customer (95% CI +₹0.54 to +₹10.20, p = 0.029). After correcting for testing three day-time outcomes, it is not significant (Holm p = 0.088). Day orders changed by +0.037 per customer (not significant). Even counting this possible day-time gain, the experiment loses ₹7.75 per customer overall.
- **Cohort view (descriptive).** I compared the 8,968 customers who became night users with the 33,032 who did not, matched on how often they ordered before launch. Their day orders per week changed by the same amount (difference −0.004). Night orders didn't take orders away from the day either.

### 9.2 Four-week forecast of night orders and margin (weeks 17-20)
![Night forecast](../outputs/bonus_forecast.svg)

I compared four simple models by fitting each on the first 28 nights and predicting the last 28:

| Model | Error per night (orders) | Error per week |
|---|---:|---:|
| **Naive (average of the last 7 nights)** | **15.1** | **0.9%** |
| Exponential smoothing | 15.4 | 1.6% |
| Decay to a plateau | 33.6 | 5.5% |
| Linear trend | 36.8 | 6.3% |

The trend models assume the early fall continues, and it doesn't: volume has levelled off. So the naive model wins.

**Forecast:**
- About **3,540 night orders a week** (80% range in week 20: 3,400 to 3,680).
- About **−₹93,000 a week**, or **−₹3.7 lakh over the 4 weeks**.
- Break-even needs about 5,540 orders a week, far above even the top of the range.

**Policy scenarios over the same 4 weeks**, based on how each experiment group ordered in weeks 13-16, after the novelty had faded:

| Scenario | Night orders | 4-week night margin |
|---|---:|---:|
| Everyone pays the ₹25 fee | 13,641 | **−₹2.21 lakh** |
| As now (half pay, half free) | 14,152 | −₹3.73 lakh |
| Everyone gets free delivery | 14,658 | −₹5.23 lakh |

### 9.3 Night P&L under policy options (supports the CFO memo)

| Option (8 post-launch weeks) | Night margin |
|---|---:|
| As run (half free delivery, 16 stores) | −₹7.15 lakh |
| Fee for everyone, 16 stores | −₹4.46 lakh |
| Fee for everyone, close Gurugram and Hyderabad nights | +₹0.16 lakh |
| Fee for everyone, 2 night stores per city, 90% of orders kept | **+₹4.23 lakh** (assumption to test in a pilot) |

By city, with the fee: Bengaluru gets 42.6 orders per store-night against a 39.1 break-even, Mumbai 36.7 vs 39.0, Gurugram 21.1 vs 39.6 and Hyderabad 21.5 vs 37.6.

---

## 10. Appendix: reproduce
```bash
pip install -r requirements.txt
python src/download_data.py
python src/run_pipeline.py
python src/experiment.py
python src/bonus.py
streamlit run app/dashboard.py
```
