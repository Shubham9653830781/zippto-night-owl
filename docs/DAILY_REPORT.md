# Daily Report: Zippto Night Owl

A day-by-day record of the project: what was done, **why**, how it was checked, and the questions to be ready for in the walkthrough.
Read this from top to bottom and you can explain the whole project.

---

## Part A: The project in one page

### The business problem
- **Zippto** is a 10-minute grocery delivery app.
- On **Mon 28 Sep 2026** it started a **night service**: delivery from **midnight to 4 AM**, in 4 cities (Bengaluru, Mumbai, Gurugram, Hyderabad).
- At the same moment it ran an **experiment**. Half the customers, picked at random, got **free delivery at night**. The other half (the *control* group) paid the normal night fee of ₹25.
- **The CFO says** nights lose money.
- **The Growth team says** nights build a habit, so customers order more overall.
- **Our job:** use the data to decide who is right.

### What we have
- **16 weeks of orders**: Mon 3 Aug to Sun 22 Nov 2026. Weeks 1-8 are before night launch, weeks 9-16 after.
- **Tables:**
  - `orders`: one row per order event, deliberately messy
  - `customers`: 42,000 customers
  - `stores`: 28 stores, 16 of them open at night
  - `riders`
  - `experiment_assignment`: which group each customer is in
- **Costs:**
  - Goods margin: **22%**
  - Packaging: **₹7** per order
  - Rider cost per order, by hour: **₹58** at night, ₹42 in the shoulder hours, ₹34 by day
  - Night store cost: **₹2,300 per store per night**

### What we must deliver (and the points)
| # | Item | Points |
|---|---|---:|
| M1 | Data quality: every issue, rows affected, fix, counts before and after | 12 |
| M2 | Unit economics: contribution margin per order by hour band and city | 18 |
| M3 | 12 business questions, with queries | 20 |
| M4 | Experiment readout: randomisation, effects, significance, novelty | 20 |
| M5 | Live dashboard with filters | 12 |
| M6 | One-page CFO memo | 10 |
| M7 | AI judgment: where AI helped and where it was wrong | 8 |
| Bonus | Day spillover, 4-week forecast, "ask the data" chat | +30 |

**Scoring:** the project is capped at 100 points. **Final score = 50% project + 50% AI walkthrough.** A mandatory item only counts if it works on the live link.

### Progress tracker
| Item | Status |
|---|---|
| M1 Data quality | ✅ Done (Day 1) |
| M2 Unit economics | ✅ Done (Day 2) |
| M3 12 questions | ✅ Done (Day 4) |
| M4 Experiment | ✅ Done (Day 3) |
| M5 Dashboard | ✅ Built and tested (Day 4); live link in README |
| M6 CFO memo | ✅ Done (Day 5), report section 1 |
| M7 AI judgment | ✅ Summary in report section 8; log in `AI_LOG.md` |
| Bonus | ✅ Spillover + forecast + policy options (Day 5) |
| Final report PDF + submission | ✅ Day 6 (`report/REPORT.pdf`, `docs/SUBMISSION.md`) |

### Words you must know
| Word | Meaning in this project |
|---|---|
| **GMV** | Gross Merchandise Value: the price of the goods in an order, before discounts |
| **Discount** | Money off from a promo code (SAVE15, NIGHT15), at most ₹75 |
| **Net GMV** | GMV minus any refund on that order |
| **Net revenue** | What Zippto keeps: 22% of (GMV − discount) + delivery fee |
| **Contribution margin** | Net revenue − rider cost − packaging − store cost. Positive means the order makes money before fixed overheads. |
| **AOV** | Average Order Value = GMV ÷ number of orders |
| **Hour band** | A group of hours: Night 00-04, Morning 06-12, Afternoon 12-17, Evening 17-22, Late 22-24 |
| **IST / UTC** | Indian Standard Time = UTC + 5 hours 30 minutes |
| **Control / treatment** | Control = normal fee. Treatment (`free_delivery`) = no night fee. |
| **Randomisation check** | Proof that the two groups were similar before the experiment, so any difference after is caused by free delivery |
| **Store-night** | One night-enabled store open for one night (00:00-04:00). 16 stores × 56 nights = 896 store-nights, each costing ₹2,300. |
| **Allocation** | Splitting a shared cost across orders. Here: ₹2,300 ÷ the orders that store delivered that night. |
| **Break-even** | The volume at which profit is exactly 0. Here: orders per store-night = ₹2,300 ÷ profit per order before store cost. |
| **Sensitivity check** | Re-running the numbers with a different reasonable assumption to see if the conclusion changes |
| **Intention-to-treat (ITT)** | Compare everyone assigned to each group, including customers who never ordered. Stops a group from "choosing" its best customers. |
| **Conversion** | Share of customers who did something at least once. Here: placed at least one night order. |
| **Frequency** | Orders per customer |
| **p-value** | How surprising the difference would be if free delivery had no effect at all. Below 0.05 = "statistically significant". |
| **95% confidence interval (CI)** | The range the true effect very likely lies in. If it doesn't include 0, the effect is significant. |
| **Sample ratio mismatch (SRM)** | When the group sizes are further from 50/50 than chance allows, a sign that assignment went wrong |
| **Standardised mean difference (SMD)** | A difference divided by the spread. Below 0.1 = groups are balanced. |
| **Holm correction** | Makes p-values stricter when you test several metrics, so one doesn't look significant just by luck |
| **Novelty effect** | People react to something new, then go back to normal. Here: the lift shrinks week by week. |
| **Delta method** | A formula for the uncertainty of a ratio such as AOV (GMV ÷ orders) when one customer has many orders |

---

## Part B: Day by day

### Day 1 · Mon 21 Dec: Data cleaning (M1)

**Goal:** turn 340,249 messy rows into a trustworthy table with exactly one row per real order. Every later number (margin, experiment, dashboard) depends on this, so mistakes here spread everywhere.

**Tools:** DuckDB (a fast SQL database that runs inside Python, no server needed) and pandas for the double-check.

**Files created today:**
| File | What it does |
|---|---|
| `sql/01_clean.sql` | All cleaning steps in SQL, with a comment on each decision |
| `src/run_pipeline.py` | Runs the SQL, saves clean tables to `data/clean/`, writes the data-quality table |
| `src/download_data.py` | Downloads the raw data (raw files are not stored in the repo) |
| `outputs/data_quality.md` | The M1 table with before and after counts (generated automatically) |
| `AI_LOG.md` | Where AI helped and where it was wrong |

#### The 6 issues: what, why, fix

**Issue 1: Test orders (917 rows) · `01_clean.sql` step 1**
- *What:* QA test orders mixed into real data. They carry three markers: `is_test = True`, customer `C_TEST_QA`, and an order ID starting with `T`. Their GMV is ₹1.
- *Why it matters:* they are not real customers and would distort counts and averages.
- *Fix:* removed. We check all three markers with OR, so a test row missing one flag is still caught. In this data all three agree exactly (917 each).

**Issue 2: City spelled 13 ways (102,084 rows) · step 2**
- *What:* Mumbai also appears as `mumbai` and `Bombay`. Bengaluru appears as `bengaluru`, `Bangalore`, `BLR`, and `bengaluru ` **with a hidden trailing space**. Gurugram appears as `Gurgaon` and `gurugram`. Hyderabad appears as `Hyd`, `hyderabad`, and `hyderabad ` with a space.
- *Why it matters:* a "by city" chart would show 13 cities instead of 4.
- *Fix:* `trim()` removes spaces, then an explicit mapping table converts each spelling to one of 4 names. We used an explicit list rather than fuzzy matching so every mapping can be checked.
- *How we caught the hidden space:* the integrity check "orders with unknown city" came back as 20,615 instead of 0. We printed the raw values inside brackets, `[hyderabad ]`, and the space became visible.

**Issue 3: UTC and IST mixed (101,970 rows) · step 3**
- *What:* there are two source systems:
  - `app` writes Indian time: `2026-11-10 18:02:19`
  - `legacy_pos` writes UTC with a `Z`: `2026-08-24T13:17:47Z`
- *Why it matters (the key point):* the whole project is about the **00:00-04:00 night window**. An order placed at 1:00 AM IST is stored by legacy_pos as 19:30 UTC the previous day. Without converting, a night order looks like an evening order, and the night numbers are wrong.
- *Fix:* every timestamp ending in `Z` gets +5 hours 30 minutes. We decide by the `Z` in the text, not by the system name, so the rule is safe even if a system changes format.

**Issue 4: Duplicates (3,685 rows) · step 4**
- *What:* the same order appears more than once, in three different ways:
  - (a) **1,127** exact copies
  - (b) **1,015** copies in the same system where only the city spelling differs
  - (c) **1,543** copies of the same order in **both** systems, one in UTC and one in IST
- *Why it matters:* counting an order twice inflates orders, GMV and revenue.
- *The trap:* a normal `drop_duplicates()` only finds type (a), because types (b) and (c) don't look identical. It would leave **2,558 duplicates** in the data.
- *Fix:* fix the city names (step 2) and time zones (step 3) **first**, then keep one row per `order_id`. When an order exists in both systems we keep the `app` copy, as the primary system.
- *Safety check:* we confirmed that, after fixing city and time, every set of copies has identical values in every business field (check "duplicate copies that disagree" = 0). So picking either copy gives the same numbers.
- *Why order matters:* step order 2 → 3 → 4 is deliberate. Removing duplicates before fixing time zones would miss type (c).

**Issue 5: Refunds as negative rows (10,005 rows) · step 5**
- *What:* a refund is stored as a separate row:
  - Its order ID is the original ID with `-R` added, e.g. `O0306630-R`
  - Its GMV is negative
  - It is timestamped **exactly 6 hours after** the original order
  - It is partial: between 20% and 100% of the original GMV, about 60% on average
- *Why it matters:*
  1. Each refund row would count as an extra order.
  2. **The 6-hour gap moves refunds into the wrong hour band.** An 8 PM order refunded at 2 AM looks like a *night order*. We found 1,461 such "night orders" before the night service even existed, and some at stores that don't open at night.
- *Fix:* take refunds out of the orders table into a separate `refunds` table, then attach each refund amount to its **original** order. Each order now has `refund_amount` and `net_gmv = gmv − refund_amount`, and the refund counts in the hour the order was placed.
- *Verified:* all 10,005 refunds match an original order, and none is larger than its order.

**Issue 6: Cancelled orders and blank delivery times (8,661 orders)**
- *What:* 8,661 orders are CANCELLED. 18,921 rows in the raw data have no `delivered_minutes`.
- *Finding:* those 18,921 blanks are **exactly** the refunded and cancelled rows. **No real delivery data is missing.**
- *Decision:* cancelled orders stay in the table, flagged with `is_delivered = false`, because some questions may ask about cancellations. Revenue, AOV, margin and on-time % use **delivered orders only**.

#### Result
| | Rows |
|---|---:|
| Raw rows | 340,249 |
| After removing test orders | 339,332 |
| After removing duplicates | 335,647 |
| After moving refunds | **325,642 real orders** |
| — delivered | 316,981 |
| — cancelled | 8,661 |
| — delivered orders with a refund | 10,005 |

**Headline numbers (delivered orders):**
- GMV: ₹17.96 crore
- AOV: ₹566.69
- On-time rate: 67.8%
- Active customers: 40,334

#### How we know it's right
1. **14 integrity checks, all 0:**
   - no unknown cities
   - no duplicate IDs
   - no night orders before launch
   - no night orders at day-only stores
   - every order's city matches its store's city
   - every customer exists and is in an experiment group
   - and more (see `outputs/data_quality.md`)
2. **Independent rebuild:** the same cleaning written separately in pandas gives exactly the same:
   - row count (325,642)
   - delivered count (316,981)
   - night orders (29,343)
   - GMV (₹179,631,206.20)
   - refunds (₹3,374,553.45)

#### Things we learned about the data (useful later)
- **Service hours:** day orders run 06:00-24:00 and night orders 00:00-04:00. There are **no orders between 04:00 and 06:00**.
- **The experiment fee is applied correctly in the data:**
  - Night, control group: ₹25 fee
  - Night, free-delivery group: ₹0
  - Day, both groups: ₹15
- **Groups:** all 42,000 customers were assigned on 28 Sep 2026: 21,098 free delivery and 20,902 control.
- **Night demand:** about 3,600-4,000 night orders a week. It is highest in launch week and drifting down, which we'll test for a novelty effect on Day 3.
- **Promo codes:**
  - `SAVE15` (~52k orders)
  - `NIGHT15` (~5k orders)
  - Both are capped at ₹75

#### Walkthrough practice: questions and answers
> **Q: Tell me about one cleaning decision you made.**
> A: Duplicates. Only 1,127 of the 3,685 duplicates were exact copies. The rest were the same order in both systems with different time zones and city spellings. I normalised city and time first, then removed duplicates on `order_id`. I checked that the copies agree on every business field after normalising, so keeping the app copy doesn't change any number.

> **Q: Why does the time zone matter so much here?**
> A: The question is about a midnight-to-4 AM window. A 1 AM IST order is stored by legacy_pos as 7:30 PM UTC the day before. Without converting, about 30% of night orders (all the legacy_pos ones) would be counted as evening orders, and the night economics would be wrong.

> **Q: How did you treat refunds?**
> A: Refunds were separate negative rows, logged 6 hours after the order. I attached each one to its original order, so the order count stays right and the refund lands in the hour the order was placed. Otherwise an 8 PM refunded order shows up as a 2 AM night order, which is how I found night orders before the service even launched.

> **Q: How do you know the cleaning is correct?**
> A: There are 14 integrity checks that must all be zero, and I rebuilt the cleaning separately in pandas. Every total matched exactly.

> **Q: Where was AI wrong?**
> A: The first approach to duplicates was a full-row `drop_duplicates()`, which misses 2,558 duplicates. The first city mapping also missed values with a trailing space. My integrity checks caught both.

> **Q: Why keep cancelled orders?**
> A: They are real customer attempts, needed for cancellation questions. I flag them and exclude them from revenue and on-time metrics.

**Next (Day 2):** unit economics, i.e. the contribution margin per order by hour band and city, and the answer to "are night orders margin-positive?"

---

### Day 2 · Tue 22 Dec: Unit economics (M2)

**Goal:** for every delivered order, work out how much money Zippto really makes after all costs, then compare night with day, city by city. This answers the CFO's question directly.

**Files created today:**
| File | What it does |
|---|---|
| `sql/02_unit_economics.sql` | Builds the margin of every delivered order, then all the summary tables |
| `src/run_pipeline.py` (updated) | Now also runs file 02 and writes the M2 tables to `outputs/` |
| `outputs/unit_economics.md` | Every M2 table in one file (generated automatically) |
| `src/charts_unit_economics.py` | Draws the 3 charts in `report/figures/` |
| `report/REPORT.md` (section 4) | The M2 write-up for the judges |

#### The answer in one line
**Night orders lose ₹24.36 each. Day orders make ₹94.88 each.** In 8 weeks nights lost ₹7.15 lakh, about ₹89,000 a week.

#### How the margin is calculated (learn this by heart)
Take one delivered order and go step by step:

```
GMV                                   e.g. ₹475   (price of the goods)
− refund on this order                             (attached in Day 1)
= net GMV
− discount                                         (promo code, max ₹75)
× 22%                                 = goods margin (Zippto keeps 22% of the sale)
+ delivery fee                        (₹15 by day; ₹25 at night, or ₹0 for free-delivery customers)
= NET REVENUE
− rider cost                          (₹58 at night, ₹42 at 22-24, ₹34 by day)
− packaging                           (₹7)
− night store cost                    (₹2,300 ÷ orders that store delivered that night)
= CONTRIBUTION MARGIN
```

**Average night order:** revenue ₹110.87 − rider ₹58 − packaging ₹7 = **+₹45.87**, then − store ₹70.23 = **−₹24.36**.
**Average day order:** revenue ₹136.69 − rider ₹34.81 − packaging ₹7 = **+₹94.88**. There is no night store cost by day.

#### Key decisions (and why)
1. **How to spread the ₹2,300 store cost.** The cost sheet says to spread it over *that store-night's* orders. So a store with 20 orders that night charges ₹115 to each order, and one with 50 orders charges ₹46. We first built a table of all 896 store-nights, *including any with zero orders*, because the cost is paid even if nobody orders. In this data every store-night had at least 10 orders, so the total charged to orders equals the total cost paid (₹20.61 lakh). A check in the SQL makes sure.
2. **Day orders get no store cost.** The cost sheet only lists the *extra* cost of opening at night. The day store costs exist anyway and don't change because of nights.
3. **Compare like with like.** The main tables use only the 8 weeks after launch, so night and day cover the same period.
4. **Refunds.** The main method treats a refund as undoing part of the sale. The harsher alternative treats the refunded cash as fully lost. Night becomes −₹34.44 instead of −₹24.36, which is still negative. **The conclusion doesn't depend on this choice.**
5. **Cancelled orders** have no revenue and no cost, so they're left out of the margin.

#### What we found
**1. Night loses money, day makes money.**
| | Night | Day |
|---|---:|---:|
| Average order (AOV) | ₹475 | ₹575 |
| Net revenue | ₹110.87 | ₹136.69 |
| Rider | ₹58 | ₹34.81 |
| Store cost | ₹70.23 | ₹0 |
| **Contribution margin** | **−₹24.36** | **+₹94.88** |

Night loses for three reasons: **smaller baskets** (17% lower AOV), **dearer riders** (₹58 vs ₹34), and **the store cost spread over too few orders**.

**2. The real problem is volume (break-even).**
- Profit per night order before store cost: ₹45.87
- Orders needed per store-night to cover ₹2,300: 2,300 ÷ 45.87 = **50**
- Orders a store actually gets: **33**
- If every customer paid the ₹25 fee, break-even drops to **39**. If everyone got free delivery, it rises to **67**.
- Only **11%** of store-nights covered their cost.

**3. The city decides.**
| City | Orders per store-night | Night CM per order |
|---|---:|---:|
| Bengaluru | 45 | −₹4.69 (almost break-even) |
| Mumbai | 40 | −₹12.34 |
| Gurugram | 23 | −₹53.49 |
| Hyderabad | 23 | −₹54.67 |

Gurugram and Hyderabad have half the volume, so they lose **78% of all the night money**.

**4. The free delivery causes most of the loss.**
- Control customers pay ₹25 at night: −₹11.17 per order.
- Free-delivery customers pay ₹0: −₹35.74 per order. They cause **79%** of the loss.
- **Important:** in Bengaluru (+₹7.57) and Mumbai (+₹1.33), night orders from customers who *pay the fee* are already profitable.

**5. It's getting slightly worse.** Night orders fell from 3,946 in week 9 to about 3,540 a week, so store cost per order rose from ₹65 to ₹73.

**6. Night service quality is good.** 80% of night orders are on time, against 67% by day. Refunds are a bit higher: 4.6% against 3.0%.

#### What M2 does NOT answer yet
Growth's argument is that nights build a **habit**: night customers might order more during the day too. That extra day profit could pay for the night loss. M2 measures nights on their own. **Day 3 (the experiment) and the bonus "day spillover" analysis test the habit argument.** So the honest answer today is: "nights lose money on their own; whether they pay off through more day orders is checked next."

#### How we know it's right
1. **5 reconciliation checks, all 0:**
   - store cost charged to orders = store cost paid
   - every delivered order has a margin
   - every order has a rider cost
   - every night order has a store cost
   - margin = revenue − costs on every row
2. **Independent rebuild in pandas** from the raw cost sheet gives the same night (−24.36), day (+94.88), break-even (50.1), city and group numbers.

#### Walkthrough practice: questions and answers
> **Q: How did you compute margin?**
> A: Per delivered order: net revenue is 22% of GMV after refunds and discounts, plus the delivery fee. Then I subtract the rider cost for that hour, ₹7 packaging, and for night orders a share of the ₹2,300 store cost, split across the orders that store delivered that night, as the cost sheet says. A night order averages −₹24.36 and a day order +₹94.88.

> **Q: Why does a day order carry no store cost?**
> A: The cost sheet only gives the incremental cost of keeping stores open at night. Day costs are fixed: they exist whether or not we run nights, so they don't belong in the night-versus-day decision.

> **Q: What if a store had a night with zero orders?**
> A: I built a table of every store-night first, so a zero-order night would still count its ₹2,300 in the totals. In this data the minimum was 10 orders, so nothing was lost, and a check confirms the cost charged to orders equals the cost paid.

> **Q: Are night orders margin-positive?**
> A: No. They're positive before the store cost (+₹45.87), but the store cost is ₹70 per order, because stores average 33 orders a night against a break-even of 50. Only Bengaluru and Mumbai come close, and only for customers paying the ₹25 fee.

> **Q: How sensitive is your answer to your assumptions?**
> A: If refunds count as full cash loss, night goes from −₹24 to −₹34. Spreading store cost differently changes which store looks worse but not the total. The conclusion holds either way.

> **Q: So should the CFO shut nights down?**
> A: Not yet. M2 shows nights lose money on their own. But if free delivery or night service makes customers order more during the day, that extra profit could cover it. I test that in the experiment readout before recommending anything.

**Next (Day 3):** the experiment readout (M4). Were the groups balanced? Did free delivery raise conversion, frequency, AOV and margin? Is the effect real (significance), and does it fade (novelty)?

---

### Day 3 · Wed 23 Dec: Experiment readout (M4)

**Goal:** half the customers got free night delivery (₹0 instead of ₹25). Did it work? This is the Growth team's argument tested properly: did it bring in more customers, more orders, bigger baskets, more profit, and does the effect last?

**Files created today:**
| File | What it does |
|---|---|
| `sql/03_experiment.sql` | Builds one row per customer (42,000) with their orders before and during the experiment, and one row per customer per week |
| `src/experiment.py` | All the statistics: balance checks, tests, confidence intervals, novelty check, by city, money impact, 2 charts |
| `outputs/experiment.md` | Every experiment table (generated) |
| `report/REPORT.md` (section 6) | The M4 write-up for the judges |

#### The answer in one line
**Free delivery makes existing night customers order more often (+15%), but brings no new customers, the effect fades to 0% by week 16, and it loses ₹7.75 per customer.** Each extra order cost ₹168 in waived fees and earns only ₹59.

#### How the experiment works (simple version)
- On 28 Sep, all 42,000 customers were split at random: **21,098 free delivery**, **20,902 control** (pay ₹25 at night).
- Because the split was random, the groups are the same in every way except the fee. So **any difference afterwards is caused by the fee**.
- We compare the two groups over weeks 9-16 (the 8 weeks of the experiment).
- **Intention-to-treat:** we count *every* customer, even those who never ordered. If we only compared customers who ordered at night, free delivery could look better just because it attracts different people.

#### Step 1: was the split really random? (randomisation check)
- **Group sizes:** 50.2% vs 49.8%. Chi-square test p = 0.34, so no problem (no "sample ratio mismatch").
- **Behaviour before the experiment (weeks 1-8):** same orders per customer (3.41 vs 3.41), same spend (₹1,973 vs ₹1,962), same city mix. **Balanced.**
- **Two tiny differences:** free-delivery customers joined 3 days later on average, and 1 percentage point more of them had ordered before. These are "significant" only because 42,000 customers is a huge sample. Their size (SMD 0.03) is far below the 0.1 limit.
- **What we did about it:** re-ran the main results with a regression that adjusts for past orders and city. Nothing changed. **So the randomisation is sound.**

#### Step 2: the effects
| What we measured | Control | Free delivery | Change | Real? |
|---|---:|---:|---:|---|
| Conversion: % who ordered at night | 21.2% | 21.5% | +0.4 pts | ❌ No (p = 0.75) |
| Frequency: night orders per customer | 0.650 | 0.747 | **+15%** | ✅ Yes (p < 0.0001) |
| AOV: ₹ per night order | 474.54 | 475.54 | +0.2% | ❌ No (p = 0.75) |
| Night margin per customer | ₹38.44 | ₹25.71 | **−₹12.73** | ✅ Yes, worse |
| Day orders per customer | 3.42 | 3.45 | +1% | ❌ No (p = 0.28) |
| **Total margin per customer** | ₹362.12 | ₹354.37 | **−₹7.75** | ✅ Yes, worse (p = 0.014) |

**In plain words:**
1. **No new customers.** The share who tried night delivery didn't change. Free delivery didn't recruit anyone.
2. **Existing night customers ordered more.** People who already ordered at night placed 3.47 orders instead of 3.07.
3. **Baskets didn't grow.** Same AOV, so nothing made up for the waived fee.
4. **Profit fell.** The ₹25 is given away on *every* night order, including the ~650 per 1,000 customers that would have happened anyway, to win only ~97 extra orders.
5. **No day habit.** Day orders didn't change significantly. The Growth team's "habit" argument isn't supported in this data.

#### Step 3: the money (per 1,000 customers, 8 weeks)
- Extra night orders: **+97**
- Fees given away: **₹16,253**
- So each extra order cost **₹16,253 ÷ 97 = ₹168**
- One night order earns **₹59** before store cost
- **Net result: −₹7,753 per 1,000 customers**, or −₹1.64 lakh across all free-delivery customers

**Why "before store cost" here:** stores are open at night for *both* groups, so the ₹2,300 is paid either way. An extra order doesn't add store cost. To judge the experiment fairly, we compare the money that actually changes. (With the M2 allocation the loss looks even bigger: −₹14.45.)

#### Step 4: novelty, i.e. does the effect last?
| Week | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lift | **+37%** | +27% | +12% | +14% | +10% | +13% | +7% | **0%** |

- **Huge at launch, gone by week 16.** It isn't even significant in weeks 15 and 16.
- A regression of the effect on week number (treated × week) confirms the effect gets smaller every week (p < 0.0001).
- **So the 8-week average of +15% overstates it.** Long-term, free delivery probably adds almost nothing.
- Meanwhile the control group (paying ₹25) is stable or slowly growing. Nights have a loyal base of customers who pay the fee.

#### Step 5: checks that the result is right
1. **Robustness:** a regression adjusted for past orders and city gives the same effects.
2. **By city:** frequency goes up in every city, and margin goes down or doesn't change in every city. It's worst in Hyderabad (−₹23 per customer).
3. **No capacity problem:** on-time is the same in both groups (80.3% vs 80.4%). The extra orders didn't slow riders down for anyone.
4. **Independent rebuild:** night orders per customer, conversion and the weekly numbers recomputed straight from the order table in pandas are identical.
5. **6 reconciliation checks in the SQL, all 0:** every customer is counted once, and order and margin totals match M2.

#### Could the result be wrong? (they WILL ask this)
1. **8 weeks is short.** Maybe a habit forms later. But the lift is *falling* every week, not growing.
2. **Maybe a small day habit is hidden by noise.** Even the best case (top of the CI: +0.091 day orders × ₹94.88) is ₹8.63 per customer, less than the ₹12.73 lost at night. **Even the best case doesn't pay back.**
3. **Tiny balance differences.** The adjusted regression changes nothing.
4. **Many metrics tested.** Holm correction was applied, and the key results stay significant.
5. **Only one price was tested.** We know ₹0 vs ₹25. We don't know what ₹10 would do.

#### Walkthrough practice: questions and answers
> **Q: How did you check the randomisation?**
> A: Three ways. The group sizes are 50.2/49.8, with chi-square p = 0.34, so there's no sample-ratio mismatch. Before the experiment both groups had the same orders, spend, active weeks and city mix. Two small differences, tenure and prior-activity share, are significant only because the sample is big. Their standardised differences are 0.03, far below 0.1, and adjusting for them in a regression doesn't change any effect.

> **Q: What was the effect on conversion, frequency, AOV and margin?**
> A: Conversion: no change (+0.4 points, not significant). Frequency: +15% night orders per customer, all from existing night users. AOV: no change. Margin: night margin per customer down ₹12.73, total margin down ₹7.75 (95% CI −₹13.93 to −₹1.57, p = 0.014).

> **Q: Why use margin before store cost for the experiment?**
> A: The night store cost is fixed. Stores are open for both groups, so an extra order doesn't add store cost. The fair comparison is the money that actually changes: fees, goods margin, rider and packaging. The M2 allocation shows a bigger loss, so my number is the conservative one.

> **Q: Is there a novelty effect?**
> A: Yes, a strong one. The lift is +37% in launch week and 0% by week 16, and it's not significant in the last two weeks. A treated × week interaction with customer-clustered standard errors shows it shrinks every week, p < 0.0001.

> **Q: Could the experiment result be wrong?**
> A: The main risks are a short window, a hidden day habit, small balance differences, and multiple testing. The trend is downward, so a longer window would likely look worse. Even the most optimistic day effect, the top of its CI at ₹8.63 per customer, doesn't cover the ₹12.73 night loss. The adjusted regression and Holm correction don't change the conclusion. What I can't rule out is a different price: only ₹0 vs ₹25 was tested.

> **Q: Why intention-to-treat?**
> A: Comparing only customers who ordered would let each group pick its best customers, which is biased. ITT compares everyone assigned, which is exactly the effect of the policy "offer free delivery".

> **Q: What do you recommend?**
> A: Stop free night delivery and keep the ₹25 fee. Its lift is temporary, it recruits nobody new, and every extra order costs ₹168 to earn ₹59.

**Next (Day 4):** the live dashboard (M5) and, as soon as they arrive, the 12 business questions (M3).

### Day 4 · Thu 24 Dec: The 12 questions (M3) and the live dashboard (M5)
**Files added today:**
- `sql/04_questions.sql`: one query per question
- `outputs/answers.md`: the answer table, generated by the pipeline
- `app/dashboard.py`: the Streamlit dashboard
- `src/download_data.py`: now uses the new v1.1 dataset link
- `requirements.txt`: adds streamlit and plotly

#### The answer in one line
All 12 questions are answered from the same cleaned tables as M1 and M2, so every number agrees with the rest of the report. The dashboard shows the same numbers live, with filters.

#### Part 1: the 12 questions (M3)
The rules that apply to every question:
- **Night** = 00:00-04:00 IST.
- **Since launch** = on or after 28 Sep 2026.
- Only delivered orders after cleaning are counted.
- A refund counts with its original order.

| # | Question | Answer | What to say about it |
|---:|---|---|---|
| 1 | Delivered orders after cleaning | **316,981** | 340,249 raw rows, minus tests and duplicates, gives 325,642 real orders. Minus 8,661 cancelled gives 316,981. |
| 2 | Net GMV by city since launch | **Bengaluru ₹3.21 cr > Mumbai ₹2.92 cr > Gurugram ₹1.70 cr > Hyderabad ₹1.68 cr** | Net = GMV − refunds |
| 3 | Night share since launch | **16.89%** | 29,343 of 173,726. It's 17.12% if cancelled orders are counted too, so I report both. |
| 4 | AOV night vs day | **₹475.08 vs ₹575.30** | Night baskets are about ₹100 smaller |
| 5 | On-time night vs day | **80.31% vs 66.58%** | Nights are *faster*: empty roads |
| 6 | Margin per order night vs day | **−₹24.36 vs +₹94.88** | Same as M2 |
| 7 | Worst city at night | **Hyderabad −₹54.67** | Gurugram is almost as bad (−₹53.49) |
| 8 | Night repeat rate | **85.72%** | 7,687 of 8,968 night customers came back |
| 9 | Refund rate night vs day | **2.72% vs 1.81%** | Refund rows are logged 6 h later, so they must be moved back to the original order |
| 10 | Duplicates removed | **3,685** | Three kinds: 1,127 exact, 1,015 city spelling, 1,543 cross-system. It's 3,702 if duplicated *test* rows count too. |
| 11 | UTC rows | **102,224** | Every `legacy_pos` row. 101,970 are left after removing tests. |
| 12 | Experiment night orders per user | **0.7467 vs 0.6501, +14.85%** | Over all 42,000 assigned users, including zeros (intention-to-treat) |

**Two questions with more than one fair reading.** For each, I give my answer and say how the other reading changes the number.
- Q3: share of *delivered* orders (16.89%) vs all orders (17.12%).
- Q10: duplicates counted after removing tests (3,685) vs before (3,702).

The interviewer may push here. The point is that I *knew* the other reading existed and chose one on purpose.

#### Part 2: the dashboard (M5)
**Tool: Streamlit** (Python) on Streamlit Community Cloud. It's free, has a public link with no login, and runs the same Python and SQL as the report. Power BI or Looker would mean copying the logic into a second tool, where the numbers could drift apart.

**How the live app gets its data.** The raw data isn't stored in the repo. On first start, the app:
1. downloads the official dataset,
2. runs the same `src/run_pipeline.py`,
3. caches the result.

This takes about 12 s. So the dashboard is *guaranteed* to match the report: it's the same code.

**What is on it (mapped to the brief):**

| Brief asks for | Where on the dashboard |
|---|---|
| Night vs day trend | Overview tab: weekly line, night vs day, with the launch week marked |
| Filters: city, hour band, week, experiment group | Sidebar. Every chart and KPI follows them |
| Drill-down | Drill-down tab: city → store → day |
| KPIs: orders, GMV, AOV, margin, repeat rate, on-time | KPI row at the top |
| Margin story | Night economics tab: waterfall from net revenue to margin, plus orders per store-night vs break-even |
| Experiment | Experiment tab: group table and the weekly novelty line |
| Definitions | Definitions tab |

**Quick-view buttons:**
- "Night orders after launch" sets the filters so the KPIs show exactly the report numbers: 29,343 orders, AOV ₹475.08, margin −₹24.36, on-time 80.3%.
- "Day orders after launch" does the same for day orders.
- "Reset all filters" puts every filter back to its default.

This is the fastest way to show the interviewer that the dashboard and report agree.

**Design choices:**
- Each city always keeps its own colour, whatever the filter.
- Night is always orange and day is always blue.
- The margin sign is printed properly ("−₹24.36", not "₹-24.36").

#### How we know it's right
1. **Automated test (Streamlit AppTest).** The app runs with no errors. The default KPIs (316,981 orders, ₹17.96 cr GMV) and the night-after-launch KPIs match the report exactly. An empty filter shows a warning instead of crashing.
2. **Cold start.** I started from an empty copy with no data folder. The app downloaded, built and opened in 12 s with the right numbers. This is exactly what happens on the live server.
3. **Screenshots of every tab** were reviewed. Overlapping labels, a "−0" label and a wrong colour were fixed.
4. **M3 answers re-computed in pandas:** all 12 identical.

#### Things that went wrong today (good walkthrough stories)
- **The organizers moved the dataset.** The old GitHub link now returns 404. I found the new v1.1 link on the portal and compared every file's checksum and size with v1: identical. The v1.1 README also says the data is unchanged. The download script tries the new link first and the old one as a fallback.
- **Decimal bug.** DuckDB stores packaging cost as an exact DECIMAL type. pandas can't add that to normal numbers, so the dashboard crashed. Fixed by converting those columns to float on load.
- **Format bug in the SQL.** I wrote `%%` to print a percent sign. DuckDB's `format()` doesn't need that, so "22%%" appeared in the output. Fixed.

#### Walkthrough practice: questions and answers
> **Q: Why Streamlit and not Power BI?**
> A: It's the same code as the analysis. The live app rebuilds its data with the exact pipeline that produced the report, so the two can't disagree. It's public with no login, and it's free to host.

> **Q: How does the dashboard calculate margin per order?**
> A: It uses the order-level margin from `sql/02_unit_economics.sql`: 22% of (GMV − refund − discount), plus the delivery fee, minus rider cost by hour, minus ₹7 packaging, minus the night store cost. That's ₹2,300 per store-night spread over that night's orders. The KPI is the average over the orders in the filter.

> **Q: Show me that the dashboard matches the report.**
> A: Click "Night orders after launch". It shows 29,343 orders, AOV ₹475.08, margin −₹24.36 and on-time 80.3%, the same as Q3-Q6 in the report.

> **Q: Q3 says 16.89%. Why not 17.12%?**
> A: The question is about orders, and I used delivered orders as the brief defines. Counting cancelled orders too gives 17.12%. I report both so the reader can choose. It doesn't change any conclusion.

> **Q: Why is the repeat rate on the dashboard different from 85.72%?**
> A: The dashboard computes repeat rate *within the current filter*. With the "night after launch" view, it gives 85.7%, the same as Q8. With all filters open, it measures repeat across all orders, which is higher (93.2%).

> **Q: The dataset link changed during the competition. How do you know your data is right?**
> A: I compared the CRC checksum and size of every file in v1 and v1.1. They're identical, and the organizers' README says the data didn't change. Only the README and the questions file were added.

**Next (Day 5):** the CFO memo (M6), the AI-judgment summary (M7), and the bonus analyses: does night use carry into the day, a 4-week night forecast, and possibly "ask the data".

### Day 5 · Fri 25 Dec: The CFO memo (M6), AI judgment (M7) and the bonus analyses
**Files added today:**
- `src/bonus.py`: spillover, forecast and policy options
- `outputs/bonus.md`: every bonus table, generated by the script
- `outputs/bonus_forecast.svg`: the forecast chart
- Report sections 1 (CFO memo), 8 (AI judgment) and 9 (Bonus) filled in

#### The answer in one line
Stop free night delivery now, and test running fewer night stores in Gurugram and Hyderabad. Night can only make money if each store gets enough orders to cover its ₹2,300 nightly cost.

#### Part 1: Does night usage carry over into day orders? (Bonus 1)
Two ways to answer, and both say **"hardly"**:
1. **The experiment (this one proves cause).** Free-delivery customers made ₹5.37 more day margin each than control customers (p = 0.029). But I tested three day-time outcomes at once. After the Holm correction for that, p = 0.088, which is not significant. Day orders: +0.037 per customer, not significant. **Important:** the ₹7.75 loss from Day 3 already includes the day orders, so even if this small gain is real, the test still loses money.
2. **The cohort view (this only describes).** I compared people who became night users with people who didn't, after grouping them by how much they ordered before launch. Their day ordering changed by the same amount (difference −0.004 orders a week). So night orders don't *steal* from day orders, and they don't *create* day orders either. This view can't prove cause, because night users chose to be night users.

#### Part 2: The 4-week forecast (Bonus 2)
**Method: a backtest.** Fit each model on the first 28 nights, predict the last 28, and see which is closest.
- "Same as last week" (naive): error 15.1 orders a night, 0.9% per week. **The winner.**
- Exponential smoothing: 15.4 a night.
- Decay to a plateau: 33.6. Linear trend: 36.8.

The trend models lose because they assume the early fall continues, and it doesn't: night orders have levelled off at about 3,540 a week.

**Forecast for weeks 17-20 (23 Nov to 20 Dec):**
- About 3,540 night orders a week.
- About −₹93,000 a week, or **−₹3.7 lakh over 4 weeks**.
- Break-even needs about 5,540 orders a week.

The forecast range widens each week ahead, because further ahead is less certain.

#### Part 3: Policy options (behind the CFO memo)
- **Fee for everyone, all 16 stores:** still −₹4.46 lakh over 8 weeks. The fee alone isn't enough.
- **Why:** with the fee, Gurugram and Hyderabad stores get about 21 orders a night but need about 39.
- **Fee + 2 night stores per city:** +₹4.23 lakh *if* 90% of orders are kept. That's an assumption, so I recommend a pilot, not a decision.
- **Fee + close Gurugram and Hyderabad nights:** about break-even (+₹16,000). This is the fallback.

#### Part 4: The CFO memo (M6), in my own words
1. Nights lose ₹24.36 an order. The cause is store cost (32.7 orders against 50.1 needed), not demand. Delivery is faster at night and 86% of night customers come back.
2. Free delivery: +15% orders but −₹7.75 margin per customer, and the lift faded to 0.
3. **Recommendations:**
   - End free delivery now (saves about ₹1.5 lakh per 4 weeks).
   - Run a 4-week pilot with 2 night stores per city in Gurugram and Hyderabad. Go/no-go rule: at least 39 orders per store-night and at least 75% on time.
   - Keep Bengaluru as it is.
4. **Risks:**
   - The consolidation saving is an assumption.
   - Only 8 weeks of data.
   - Costs come from the brief.
   - Night refunds are higher.

#### Part 5: AI judgment (M7)
Report section 8 lists 8 places the AI was wrong, how each was caught, and what it would have cost. It also lists **my own calls**: decisions that needed judgement, not code. **Read that list and make sure each one is truly your view. The interviewer will ask.**

#### Something that went wrong today (a good walkthrough story)
**The scenario bug.** My first scenario table said "everyone pays the fee" would give *more* night orders than "everyone gets free delivery". That can't be right. I had scaled orders by each group's share of *orders* instead of its share of *customers*. After the fix: fee 13,641 orders vs free 14,658. The lesson: always check that a result points the way common sense says it should.

#### Walkthrough practice: questions and answers
> **Q: Your memo says end free delivery. Couldn't it pay off later, through loyalty?**
> A: The test checked that. The lift fell from +37% in week 9 to about 0% by week 16, and free-delivery customers didn't order more by day either (not significant after correction). So there's no sign of a long-term payback, and every week costs money.

> **Q: Why recommend a pilot instead of just closing Gurugram and Hyderabad nights?**
> A: Closing them only gets night to about break-even. Consolidating to 2 stores could earn +₹4.2 lakh per 8 weeks, but that rests on keeping 90% of orders at the same rider cost, which I can't know from this data. A 4-week pilot with a clear go/no-go rule tests it cheaply, and closing remains the fallback.

> **Q: How did you choose the forecast model?**
> A: A backtest. I fit four models on the first 4 weeks and predicted the next 4. The naive model was most accurate (0.9% weekly error), because night volume levelled off after the novelty wore off. A trend model would have kept forecasting decline.

> **Q: How sure are you about the forecast?**
> A: For 4 weeks with stable volume, fairly sure: the 80% range is about ±4%. The bigger risks are things the data can't see, like the fee coming back, a store closing, or December festivals. So I'd treat it as the "nothing changes" case.

> **Q: Does night cannibalise day orders?**
> A: No. Night users' day orders per week changed by the same amount as everyone else's (difference −0.004 orders a week).

**Next (Day 6, Sat 26 Dec):** a final read of the whole report, the PDF, the 3-line description, an incognito check of every link, and submission. The "ask the data" chat only if time allows.

### Day 6 · Sat 26 Dec: Final review, PDF report, submission
**Files added today:**
- `report/REPORT.pdf`: the final 14-page report (the CFO memo is page 2)
- `src/build_report_pdf.py`: builds the PDF from `report/REPORT.md`
- `docs/SUBMISSION.md`: exactly what to paste into each portal field

#### What I checked against the brief's "Before you submit" list
1. **Commits across the 5 days:** commits on 21, 22, 23, 24, 25 and 26 Dec.
2. **Queries match the numbers:** I copied the repo from GitHub into an empty folder, rebuilt everything from the raw zip, and compared. Every output table and every chart came out **byte for byte identical**. This is the strongest proof that the report and the code agree.
3. **All 12 questions answered:** report section 5.
4. **CFO memo is one page:** it's page 2 of the PDF, alone on its page. The rubric asks for "the decision, 3 pieces of evidence and the risks", so the memo now labels them **Decision**, **Evidence 1-3** and **Risks**.
5. **Dashboard opens without login:** set to public in Streamlit.

#### Small fixes from the final read
- Removed the "working draft" note.
- Q6 note: there were no zero-order store-nights (every one had at least 10 orders), so I reworded it.
- Refunds: 4.62% vs 2.99% is the share of *orders* refunded; Q9's 2.72% vs 1.81% is the share of *GMV*. Both are now labelled, so they don't look contradictory.
- "Free delivery *causes* 79% of the night loss" became "*accounts for*": it's a share, not a causal claim.

#### Walkthrough practice: last questions
> **Q: How do you know the numbers in your report are right?**
> A: Three ways. Every cleaning step has integrity checks that must equal 0. All key numbers were rebuilt independently in pandas. And on the last day I rebuilt the whole project from the raw data in an empty folder: every output matched byte for byte.

> **Q: Your refund rate is 4.62% in one place and 2.72% in another. Which is right?**
> A: Both. 4.62% of night orders had a refund; refunds were 2.72% of night GMV, because most refunds are partial.

> **Q: In one sentence, what should the CFO do?**
> A: Charge the ₹25 night fee to everyone now, and trial 2 night stores per city in Gurugram and Hyderabad. Night only pays when each store gets about 39+ orders a night.
