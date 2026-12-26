# Submission sheet (Round 2 · Data Analyst (Gen AI) · Build)

Copy each field into the portal exactly as written. Links lock once you submit.

| Portal field | What to paste |
|---|---|
| Repository with your SQL or notebook | https://github.com/Shubham9653830781/zippto-night-owl |
| Live dashboard link | https://zippto-night-owl-sm9653.streamlit.app |
| Report link | https://github.com/Shubham9653830781/zippto-night-owl/blob/main/report/REPORT.pdf |

## What you built, in 3 lines (550 of 600 characters)
```
Decides if Zippto's 00-04 AM delivery pays: fixes 6 planted data issues, builds margin per order (night -₹24.36 vs day +₹94.88) and reads the free-delivery A/B test (+15% night orders, -₹7.75 margin per user, lift fades to 0 by week 8).
Built in DuckDB SQL + Python (pandas, statsmodels); every number rebuilds from raw data. Live Streamlit dashboard with filters and drill-down, CFO memo, 4-week forecast.
Next: end free delivery and pilot 2 night stores per city in Gurugram and Hyderabad, tracking orders per store-night against the 39 break-even.
```

## The brief's "Before you submit" checklist
| Check | Status |
|---|---|
| Repo is public, with commits across the 5 days | ✅ Commits on 21, 22, 23, 24, 25 and 26 Dec |
| Dashboard opens in an incognito window, filters work | ✅ Set to public in Streamlit; filters and quick views tested; cold start on Streamlit's servers takes about 1 minute. **Open it once in an incognito window right before submitting, so it is awake.** |
| Report answers all 12 business questions | ✅ Report section 5 (and `outputs/answers.md`) |
| CFO memo is in the report (1 page) | ✅ Report section 1, page 2 of the PDF, exactly one page |
| Queries in the repo match the numbers in the report | ✅ Fresh rebuild from the raw zip (26 Dec) reproduces every output file and chart byte for byte |

## Requirement → where it is
| Requirement | Report section | Code |
|---|---|---|
| M1 Data quality | 3 | `sql/01_clean.sql` |
| M2 Unit economics | 4 | `sql/02_unit_economics.sql` |
| M3 12 questions | 5 | `sql/04_questions.sql` |
| M4 Experiment | 6 | `sql/03_experiment.sql`, `src/experiment.py` |
| M5 Dashboard | 7 | `app/dashboard.py` |
| M6 CFO memo | 1 | — |
| M7 AI judgment | 8 | `AI_LOG.md` |
| Bonus: day spillover, 4-week forecast | 9 | `src/bonus.py` |

## Declaration
"My repo is public, my dashboard and report open without a login, and I did this analysis myself." Tick it only after reading the report and `docs/DAILY_REPORT.md`, so you can explain every step in the walkthrough.
