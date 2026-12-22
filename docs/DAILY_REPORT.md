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
| M3 12 questions | ⏳ waiting for the questions |
| M4 Experiment | ⏳ Day 3 |
| M5 Dashboard | ⏳ Day 4 |
| M6 CFO memo | ⏳ Day 5 |
| M7 AI log | 🔄 updated daily in `AI_LOG.md` |
| Bonus | ⏳ Day 5-6 |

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
