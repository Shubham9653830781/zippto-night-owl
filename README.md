# Zippto Night Owl: are late-night orders making or losing money?

India AI Open · Round 2 · Data Analyst (Gen AI) · Build

Zippto launched midnight-to-4 AM delivery in 4 cities on 28 Sep 2026 and waived the night delivery fee for a random half of customers. This repo cleans 16 weeks of orders, builds contribution margin per order, answers the 12 business questions, reads out the free-delivery experiment and powers the dashboard.

| Deliverable | Link |
|---|---|
| Report (incl. CFO memo) | [report/REPORT.pdf](report/REPORT.pdf) · [read on GitHub](report/REPORT.md) |
| Live dashboard | [zippto-night-owl-sm9653.streamlit.app](https://zippto-night-owl-sm9653.streamlit.app) (if it shows "Zzzz", click *Yes, get this app back up!*: it opens in about a minute) |

## How to reproduce

```bash
pip install -r requirements.txt
python src/download_data.py   # raw CSVs -> data/raw/
python src/run_pipeline.py    # runs sql/*.sql in order -> data/clean/*.parquet + outputs/
python src/charts_unit_economics.py   # M2 charts -> report/figures/
python src/experiment.py              # M4 tests, CIs, charts -> outputs/experiment.md
python src/bonus.py                   # Bonus: day spillover, 4-week forecast, policy options -> outputs/bonus.md
streamlit run app/dashboard.py        # M5 dashboard (builds the data itself if data/clean is missing)
```

## Repo layout

| Path | What it is |
|---|---|
| `sql/01_clean.sql` | Data cleaning (M1): test orders, city names, UTC/IST, duplicates, refunds, plus integrity checks |
| `sql/02_unit_economics.sql` | Unit economics (M2): margin per delivered order, store-night cost allocation, tables by hour band, city, group, week; break-even |
| `sql/03_experiment.sql` | Experiment (M4): one row per customer (pre and post behaviour) and per customer-week |
| `sql/04_questions.sql` | The 12 business questions (M3): one query per question |
| `app/dashboard.py` | Streamlit dashboard (M5): filters, KPIs, night vs day trend, city → store → day drill-down, margin waterfall, experiment |
| `src/download_data.py` | Downloads the raw dataset into `data/raw/` |
| `src/run_pipeline.py` | Runs every SQL file in order, exports clean tables to `data/clean/`, writes the generated tables in `outputs/` |
| `src/charts_unit_economics.py` | M2 charts → `report/figures/` |
| `outputs/data_quality.md` | M1 table: issue, rows affected, fix, rows before and after (generated) |
| `src/bonus.py` | Bonus: night-to-day spillover (experiment + cohort), 4-week forecast with backtest, night P&L under policy options |
| `src/experiment.py` | M4 statistics: randomisation checks, z / Welch / delta-method tests, Holm, novelty, by city, charts |
| `outputs/unit_economics.md` | All M2 tables (generated) |
| `outputs/experiment.md` | All M4 tables (generated) |
| `docs/SUBMISSION.md` | Submission sheet: links, 3-line description, checklist |
| `src/build_report_pdf.py` | Builds `report/REPORT.pdf` from `report/REPORT.md` |
| `outputs/bonus.md` | Bonus tables: spillover, forecast backtest and forecast, policy options (generated) |
| `outputs/answers.md` | The 12 answers with notes (generated) |
| `report/REPORT.md` | The submission report (exported to PDF at the end) |
| `docs/DAILY_REPORT.md` | Day-by-day project journal: what was done, why, and how it was checked |
| `AI_LOG.md` | M7: where AI helped, how it was checked, where it was wrong |

## Key definitions

- **Time zone:** everything in IST. `legacy_pos` timestamps are UTC (`...Z`) and are shifted +5:30.
- **Night:** order placed 00:00-03:59 IST. Service runs 06:00-24:00 by day and 00:00-04:00 by night; there are no orders 04:00-06:00.
- **Hour bands:** Night 00-04 · Morning 06-12 · Afternoon 12-17 · Evening 17-22 · Late 22-24.
- **Weeks:** week 1 starts Mon 3 Aug 2026. Night launch and experiment start on Mon 28 Sep = week 9 (weeks 1-8 pre, 9-16 post).
- **Refunds:** attached to the original order (`net_gmv = gmv - refund_amount`) and counted in the original order's hour, not at refund time.
- **On time:** delivered orders where `delivered_minutes <= promised_minutes`.

## Headline so far

- **M1:** 340,249 raw rows → 325,642 real orders (details below).
- **M2:** night orders lose **₹24.36** each after the ₹2,300 store-night cost (day orders earn **+₹94.88**); nights lost ₹7.15 lakh in 8 weeks. Break-even needs 50 orders per store-night; stores average 33.
- **M3:** all 12 answers in [`outputs/answers.md`](outputs/answers.md), e.g. night share since launch 16.89%, night repeat rate 85.72%, worst night city Hyderabad (−₹54.67 per order).
- **M4:** free delivery lifts night orders per customer **+15%** but not conversion or AOV; the lift fades from +37% (week 9) to 0% (week 16); total margin per customer falls **₹7.75** (95% CI −13.93 to −1.57). Each extra order costs ₹168 in waived fees to earn ₹59.
- **Bonus:** no meaningful spillover into day orders; night orders forecast flat at ~3,540/week (−₹3.7 L over the next 4 weeks); with the fee and 2 night stores per city night could earn +₹4.2 L per 8 weeks (pilot to test).
- **CFO memo:** end free night delivery now; pilot fewer night stores in Gurugram and Hyderabad; keep Bengaluru (report section 1).

## Data quality summary (M1)

340,249 raw rows → **325,642 real orders** (316,981 delivered, 8,661 cancelled; 10,005 delivered orders carry a refund). Full table with counts: [`outputs/data_quality.md`](outputs/data_quality.md).
