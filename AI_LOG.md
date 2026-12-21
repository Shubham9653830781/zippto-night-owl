# AI log (M7)

Where AI helped, how I checked it, and where it was wrong. Updated every day.

| Date | Task | What the AI did | How I checked it | Verdict |
|---|---|---|---|---|
| 21 Dec | Profiling | Listed candidate data issues from the brief and ran profiling queries | Re-ran each count myself in DuckDB and pandas | Correct |
| 21 Dec | Duplicates | The obvious approach (`drop_duplicates()` on full rows) removes only 1,127 rows | Grouped by `order_id`: 3,685 extra rows in total. 1,015 differ only in city spelling and 1,543 are the same order in both systems with UTC vs IST time | **Wrong at first.** A full-row de-dup misses 2,558 duplicates. Fixed by normalising city and time first, then de-duplicating on `order_id` |
| 21 Dec | City mapping | First mapping missed 20,615 rows | Integrity check "unknown city after mapping" was not 0; inspected raw values with brackets around them | **Wrong at first.** `"bengaluru "` and `"hyderabad "` have trailing spaces. Fixed with `trim()` |
| 21 Dec | Refunds | Spotted refund rows timestamped exactly 6 h after the original order | Joined each `-R` row to its original: all 10,005 match, the gap is always 6:00:00, the amount is 20-100% of GMV | Correct. Refunds attached to the original order so they don't create fake night orders |
| 21 Dec | Verification | Cleaning written in SQL (DuckDB) | Rebuilt the same cleaning independently in pandas: row count, delivered count, night count, GMV and refund total all match exactly | Verified |

## Where I chose not to rely on AI
- _(fill in as you go: e.g. the final business decision in the CFO memo)_
