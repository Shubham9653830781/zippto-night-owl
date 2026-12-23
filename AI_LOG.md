# AI log (M7)

Where AI helped, how I checked it, and where it was wrong. Updated every day.

| Date | Task | What the AI did | How I checked it | Verdict |
|---|---|---|---|---|
| 21 Dec | Profiling | Listed candidate data issues from the brief and ran profiling queries | Re-ran each count myself in DuckDB and pandas | Correct |
| 21 Dec | Duplicates | The obvious approach (`drop_duplicates()` on full rows) removes only 1,127 rows | Grouped by `order_id`: 3,685 extra rows in total. 1,015 differ only in city spelling and 1,543 are the same order in both systems with UTC vs IST time | **Wrong at first.** A full-row de-dup misses 2,558 duplicates. Fixed by normalising city and time first, then de-duplicating on `order_id` |
| 21 Dec | City mapping | First mapping missed 20,615 rows | Integrity check "unknown city after mapping" was not 0; inspected raw values with brackets around them | **Wrong at first.** `"bengaluru "` and `"hyderabad "` have trailing spaces. Fixed with `trim()` |
| 21 Dec | Refunds | Spotted refund rows timestamped exactly 6 h after the original order | Joined each `-R` row to its original: all 10,005 match, the gap is always 6:00:00, the amount is 20-100% of GMV | Correct. Refunds attached to the original order so they don't create fake night orders |
| 21 Dec | Verification | Cleaning written in SQL (DuckDB) | Rebuilt the same cleaning independently in pandas: row count, delivered count, night count, GMV and refund total all match exactly | Verified |
| 22 Dec | Store-cost allocation | Built a table of every store-night (including zero-order nights) before spreading the ₹2,300 | Check: store cost allocated to orders = cost paid (₹20.61 lakh), difference 0 | Correct |
| 22 Dec | Store-night profitability | First version estimated "% of store-nights profitable" by multiplying each night's order count by the *average* profit per order: 7.6% | Recomputed exactly from each store-night's own orders: 11.3% | **Wrong at first.** An average hides the mix of fee-paying and free-delivery orders on each night. Replaced with the exact per-store-night sum |
| 22 Dec | Chart title | Drafted the break-even chart title as "Every city is below break-even" | Looked at the rendered chart: Bengaluru (45) and Mumbai (40) are *above* the fee-charged break-even line (39) | **Wrong.** Rewrote it as "No city reaches today's break-even (50)", which is true for the fee mix actually charged |
| 22 Dec | Margin numbers | Wrote the margin SQL | Rebuilt night CM, day CM, break-even, city and group figures in a separate pandas script straight from the cost sheet: all identical | Verified |
| 23 Dec | Experiment design | Proposed intention-to-treat over all 42,000 customers, Welch / z-tests, delta method for AOV, Holm correction, customer-clustered SEs for the week interaction | Checked each choice against the unit of randomisation (the customer); confirmed every assigned customer is in the table and totals match M2 (6 checks = 0) | Correct |
| 23 Dec | Experiment script | First version named the control group `C`, which silently hid the regression library's `C()` function, so the city-adjusted model crashed | Read the error trace; renamed the groups | **Wrong at first.** Then my automatic rename also changed the coefficient label `treated[T.True]` into `treated[tr.True]`, a second bug, caught by the next error and fixed by hand |
| 23 Dec | Which margin to judge the experiment on | Used margin *before* the fixed night store cost as the primary metric, M2 allocated margin as secondary | Stores are open for both groups, so the store cost doesn't change with the fee; the allocated version mixes the groups' orders on the same store-night | Correct; the allocated loss (−₹14.45) is bigger, so the headline (−₹7.75) is the conservative number |
| 23 Dec | Novelty chart | First draft put both line labels at week 16, where the lines meet, so they overlapped; the title printed "−0%" | Looked at the rendered chart | **Wrong.** Switched to a legend, and the title now says "about 0%" |
| 23 Dec | Experiment numbers | Wrote the readout | Recomputed night orders per customer, conversion, the Welch p-value and the week-9 and week-16 figures directly from the cleaned orders in pandas: identical | Verified |

## Where I chose not to rely on AI
- _(fill in as you go: e.g. the final business decision in the CFO memo)_
