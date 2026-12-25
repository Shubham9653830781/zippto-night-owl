"""Bonus analyses.

B1  Does night usage spill over into day orders?
    (a) Experiment (causal): free delivery vs control on day orders, day GMV and day margin per
        assigned customer, adjusted for pre-period orders and city (HC1 errors), Holm-corrected.
    (b) Cohort view (descriptive): customers who became night users vs those who did not -
        change in day orders per week, before vs after launch, matched on pre-period activity.
B2  4-week forecast of night orders and night margin (weeks 17-20, 23 Nov - 20 Dec 2026).
    Four simple models are compared on a backtest (fit on the first 28 nights, predict the
    last 28); the most accurate is refitted on all 56 nights. Margin = orders x margin per
    order before store cost - the fixed store cost (16 stores x 7 nights x Rs 2,300).
    Two policy scenarios use the experiment's measured effects.
B3  Night P&L under policy options (supports the CFO memo), on the 8 post-launch weeks:
    fee for everyone (orders scaled to the control group's level), with all 16 night stores,
    with Gurugram and Hyderabad nights closed, or consolidated to 2 night stores per city
    keeping 90% of orders (an assumption to be tested in a pilot, not a measured effect).

Writes outputs/bonus.md and outputs/bonus_*.svg.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.optimize import curve_fit
from statsmodels.stats.multitest import multipletests
from statsmodels.tsa.holtwinters import SimpleExpSmoothing

ROOT = Path(__file__).resolve().parents[1]
CLEAN, OUT = ROOT / "data" / "clean", ROOT / "outputs"
plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "zippto", "font.family": "DejaVu Sans",
                     "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, GREY, INK = "#257de0", "#f47230", "#8a8f98", "#222222"
STORE_NIGHT_COST, NIGHT_STORES = 2300, 16
WEEKLY_STORE_COST = STORE_NIGHT_COST * NIGHT_STORES * 7  # Rs 257,600


def floats(df):
    for col in df.columns:
        if df[col].dtype == object:
            try:
                df[col] = df[col].astype(float)
            except (TypeError, ValueError):
                pass
    return df


# ------------------------------------------------------------------ B1 spillover
def spillover():
    c = floats(pd.read_parquet(CLEAN / "exp_customers.parquet"))
    c["treated"] = c.treated.astype(int)
    rows = []
    for y, label in [("day_orders", "Day orders per customer"), ("day_gmv", "Day GMV per customer (Rs)"),
                     ("day_cm", "Day margin per customer (Rs)")]:
        m = smf.ols(f"{y} ~ treated + pre_orders + C(city)", c).fit(cov_type="HC1")
        lo, hi = m.conf_int().loc["treated"]
        rows.append(dict(outcome=label, control=c.loc[c.treated == 0, y].mean(),
                         free_delivery=c.loc[c.treated == 1, y].mean(), effect=m.params["treated"],
                         ci_low=lo, ci_high=hi, p=m.pvalues["treated"]))
    exp = pd.DataFrame(rows)
    exp["p_holm"] = multipletests(exp.p, method="holm")[1]

    # cohort view: became a night user (>=1 night order after launch) vs did not
    c["adopter"] = c.night_orders > 0
    c["change"] = c.day_orders / 8 - c.pre_orders / 8  # day orders per week, after minus before
    c["bucket"] = pd.cut(c.pre_orders, [-1, 0, 2, 4, 6, 10, 10_000],
                         labels=["0", "1-2", "3-4", "5-6", "7-10", "11+"])
    by = c.groupby(["bucket", "adopter"], observed=True).change.mean().unstack()
    n = c.groupby(["bucket", "adopter"], observed=True).size().unstack()
    weights = n[True] / n[True].sum()
    matched = ((by[True] - by[False]) * weights).sum()
    raw = c.groupby("adopter").agg(customers=("customer_id", "size"), pre_w=("pre_orders", "mean"),
                                   post_w=("day_orders", "mean"))
    raw[["pre_w", "post_w"]] /= 8
    raw["change"] = raw.post_w - raw.pre_w
    return exp, raw, matched


# ------------------------------------------------------------------ B2 forecast
def decay(t, a, b, tau):
    return a + b * np.exp(-t / tau)


def fit_predict(name, t_train, y_train, t_future):
    if name == "Naive (last 7 nights)":
        return np.full(len(t_future), y_train[-7:].mean()), y_train - y_train.mean()
    if name == "Linear trend":
        k = np.polyfit(t_train, y_train, 1)
        return np.polyval(k, t_future), y_train - np.polyval(k, t_train)
    if name == "Decay to a plateau":
        p, _ = curve_fit(decay, t_train, y_train, p0=[y_train[-7:].mean(), 80, 10],
                         bounds=([0, 0, 1], [5000, 2000, 200]), maxfev=20000)
        return decay(t_future, *p), y_train - decay(t_train, *p)
    if name == "Exponential smoothing":
        m = SimpleExpSmoothing(y_train, initialization_method="estimated").fit()
        return np.full(len(t_future), m.forecast(1)[0]), y_train - m.fittedvalues
    raise ValueError(name)


MODELS = ["Naive (last 7 nights)", "Linear trend", "Decay to a plateau", "Exponential smoothing"]


def forecast():
    oe = floats(pd.read_parquet(CLEAN / "order_economics.parquet"))
    night = oe[oe.is_night].copy()
    night["cm_before_store"] = night.net_revenue - night.rider_cost - night.packaging_cost
    daily = night.groupby("order_date").size().sort_index()
    y = daily.to_numpy(float)
    t = np.arange(1, len(y) + 1, dtype=float)  # night 1 = Mon 28 Sep

    # backtest: first 28 nights -> last 28 nights
    back = []
    for name in MODELS:
        pred, _ = fit_predict(name, t[:28], y[:28], t[28:])
        err = pred - y[28:]
        back.append(dict(model=name, mae=np.abs(err).mean(), bias=err.mean(),
                         weekly_mape=100 * np.mean(np.abs(pred.reshape(4, 7).sum(1) - y[28:].reshape(4, 7).sum(1))
                                                   / y[28:].reshape(4, 7).sum(1))))
    back = pd.DataFrame(back).sort_values("mae").reset_index(drop=True)
    best = back.model[0]

    # refit on all 56 nights, forecast nights 57-84
    t_f = np.arange(57, 85, dtype=float)
    pred, resid = fit_predict(best, t, y, t_f)
    sd = resid[-28:].std(ddof=1)
    lag1 = np.corrcoef(resid[:-1], resid[1:])[0, 1]
    weekly_pred = pred.reshape(4, 7).sum(1)
    # weekly band: daily noise summed over 7 nights, plus level uncertainty (sd of the last 4 weekly
    # totals around the model), whichever is wider - kept deliberately conservative
    week_sd = max(sd * np.sqrt(7), pd.Series(y[-28:]).groupby(np.arange(28) // 7).sum().std(ddof=1))

    # margin per order before store cost: last 4 weeks, overall and by group
    last4 = night[night.week_num >= 13]
    cmb = last4.cm_before_store.mean()
    by_g = last4.groupby("experiment_group").agg(orders=("order_id", "size"), cmb=("cm_before_store", "mean"))
    share = by_g.orders / by_g.orders.sum()  # each group's share of night orders
    cust = pd.read_parquet(CLEAN / "exp_customers.parquet").experiment_group.value_counts(normalize=True)
    wk = pd.DataFrame({"week": [17, 18, 19, 20],
                       "week_start": pd.date_range("2026-11-23", periods=4, freq="7D").strftime("%d %b"),
                       "orders": weekly_pred,
                       "h": [1, 2, 3, 4]})
    # range widens with the horizon (random-walk style: sd x sqrt(weeks ahead))
    wk["low80"] = wk.orders - 1.2816 * week_sd * np.sqrt(wk.h)
    wk["high80"] = wk.orders + 1.2816 * week_sd * np.sqrt(wk.h)
    wk = wk.drop(columns="h")
    wk["margin"] = wk.orders * cmb - WEEKLY_STORE_COST
    wk["margin_low"] = wk.low80 * cmb - WEEKLY_STORE_COST
    wk["margin_high"] = wk.high80 * cmb - WEEKLY_STORE_COST

    # scenarios over the 4 forecast weeks: everyone pays the Rs 25 fee / everyone gets free delivery.
    # Each uses that group's night orders per customer and margin per order (weeks 13-16).
    total = wk.orders.sum()
    scen = []
    for g, label in [(None, "As now (half pay the fee, half free)"), ("control", "Everyone pays the Rs 25 fee"),
                     ("free_delivery", "Everyone gets free delivery")]:
        if g is None:
            o, m = total, cmb
        else:
            # if every customer behaved like group g: g's orders / g's share of customers
            o, m = total * share[g] / cust[g], by_g.cmb[g]
        scen.append(dict(scenario=label, orders=o, cm_before_store=m,
                         margin=o * m - 4 * WEEKLY_STORE_COST))
    scen = pd.DataFrame(scen)
    breakeven_week = WEEKLY_STORE_COST / cmb

    # chart
    fig, ax = plt.subplots(figsize=(9, 4.2))
    hist_w = pd.Series(y).groupby(np.arange(56) // 7).sum().to_numpy()
    ax.plot(range(9, 17), hist_w, color=BLUE, marker="o", lw=2, ms=7, mec="white", mew=1.5, label="Actual")
    ax.fill_between(wk.week, wk.low80, wk.high80, color=ORANGE, alpha=0.18, lw=0, label="80% range")
    ax.plot([16] + wk.week.tolist(), [hist_w[-1]] + wk.orders.tolist(), color=ORANGE, marker="o", lw=2, ms=7,
            mec="white", mew=1.5, ls="--", label="Forecast")
    ax.axhline(breakeven_week, color=GREY, lw=1.2, ls=":")
    ax.text(9, breakeven_week + 60, f"break-even ≈ {breakeven_week:,.0f} night orders/week", color="#555555", fontsize=10)
    ax.set_xticks(range(9, 21))
    ax.set_xlabel("Week (week 17 starts Mon 23 Nov)")
    ax.set_ylabel("Night orders per week")
    ax.set_ylim(0, breakeven_week * 1.15)
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.grid(axis="y", color="#e6e6e6")
    ax.legend(frameon=False, loc="lower left", ncol=3)
    ax.set_title("Night orders are levelling off well below break-even", loc="left", fontsize=13, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "bonus_forecast.svg", metadata={"Date": None})
    plt.close(fig)
    return back, best, wk, scen, cmb, breakeven_week, sd, lag1, by_g


# ------------------------------------------------------------------ B3 policy options
def policy_options():
    oe = floats(pd.read_parquet(CLEAN / "order_economics.parquet"))
    n = oe[oe.is_night].copy()
    n["cmb"] = n.net_revenue - n.rider_cost - n.packaging_cost
    cust = pd.read_parquet(CLEAN / "exp_customers.parquet")
    frac = cust.groupby(["city", "experiment_group"]).size() / cust.groupby("city").size()
    nights = n.order_date.nunique()
    rows = []
    for city, d in n.groupby("city"):
        stores = d.store_id.nunique()
        ctl = d[d.experiment_group == "control"]
        o_fee, m_fee = len(ctl) / frac[(city, "control")], ctl.cmb.mean()
        rows.append({"City": city, "Night stores": stores, "Margin now (Rs)": d.contribution_margin.sum(),
                     "Orders/store-night, fee for all": o_fee / (stores * nights),
                     "Break-even orders/store-night (fee)": STORE_NIGHT_COST / m_fee,
                     "Fee for all, all stores (Rs)": o_fee * m_fee - stores * nights * STORE_NIGHT_COST,
                     "Fee for all, 2 stores, 90% of orders kept (Rs)":
                         o_fee * 0.9 * m_fee - 2 * nights * STORE_NIGHT_COST})
    t = pd.DataFrame(rows)
    tot = {"City": "**Total**", "Night stores": t["Night stores"].sum(), "Margin now (Rs)": t["Margin now (Rs)"].sum(),
           "Orders/store-night, fee for all": float("nan"), "Break-even orders/store-night (fee)": float("nan"),
           "Fee for all, all stores (Rs)": t["Fee for all, all stores (Rs)"].sum(),
           "Fee for all, 2 stores, 90% of orders kept (Rs)": t["Fee for all, 2 stores, 90% of orders kept (Rs)"].sum()}
    close_two = t.loc[t.City.isin(["Bengaluru", "Mumbai"]), "Fee for all, all stores (Rs)"].sum()
    return pd.concat([t, pd.DataFrame([tot])], ignore_index=True), close_two


# ------------------------------------------------------------------ write
def md(df, fmt):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---:" if c in fmt else "---" for c in cols) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(fmt[c].format(r[c]) if c in fmt else str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


def main():
    exp, raw, matched = spillover()
    back, best, wk, scen, cmb, be, sd, lag1, by_g = forecast()
    pol, close_two = policy_options()
    out = ["# Bonus analyses (generated by `src/bonus.py`)", "",
           "## B1. Does night usage spill over into day orders?", "",
           "### (a) Experiment: free night delivery vs control, day-time outcomes after launch", "",
           "All 42,000 assigned customers (intention-to-treat). Effect adjusted for pre-period orders and city, HC1 errors; Holm correction across the three outcomes.", "",
           md(exp.rename(columns={"outcome": "Outcome", "control": "Control", "free_delivery": "Free delivery",
                                  "effect": "Adjusted effect", "ci_low": "95% CI low", "ci_high": "95% CI high",
                                  "p": "p", "p_holm": "p (Holm)"}),
              {"Control": "{:,.3f}", "Free delivery": "{:,.3f}", "Adjusted effect": "{:+,.3f}",
               "95% CI low": "{:+,.3f}", "95% CI high": "{:+,.3f}", "p": "{:.3f}", "p (Holm)": "{:.3f}"}), "",
           "### (b) Cohort view: customers who became night users vs those who did not", "",
           md(raw.reset_index().rename(columns={"adopter": "Became a night user", "customers": "Customers",
                                                "pre_w": "Day orders/week before", "post_w": "Day orders/week after",
                                                "change": "Change"}),
              {"Customers": "{:,.0f}", "Day orders/week before": "{:.3f}", "Day orders/week after": "{:.3f}",
               "Change": "{:+.3f}"}), "",
           f"Difference in change, matched on pre-period orders: **{matched:+.4f} day orders per week** (descriptive, not causal: night users chose to be night users).", "",
           "## B2. Four-week night forecast (weeks 17-20)", "",
           "### Backtest: fit on nights 1-28, predict nights 29-56", "",
           md(back.rename(columns={"model": "Model", "mae": "MAE (orders/night)", "bias": "Bias",
                                   "weekly_mape": "Weekly error %"}),
              {"MAE (orders/night)": "{:.1f}", "Bias": "{:+.1f}", "Weekly error %": "{:.1f}"}), "",
           f"Chosen model: **{best}**, refitted on all 56 nights. Residual SD {sd:.1f} orders/night; lag-1 autocorrelation {lag1:+.2f}.", "",
           "### Forecast", "",
           md(wk.rename(columns={"week": "Week", "week_start": "Starts", "orders": "Night orders",
                                 "low80": "80% low", "high80": "80% high", "margin": "Night margin (Rs)",
                                 "margin_low": "Margin at 80% low", "margin_high": "Margin at 80% high"}),
              {"Night orders": "{:,.0f}", "80% low": "{:,.0f}", "80% high": "{:,.0f}", "Night margin (Rs)": "{:+,.0f}",
               "Margin at 80% low": "{:+,.0f}", "Margin at 80% high": "{:+,.0f}"}), "",
           f"Margin per night order before store cost (weeks 13-16): Rs {cmb:.2f}. Fixed store cost Rs {WEEKLY_STORE_COST:,} per week. "
           f"Break-even: **{be:,.0f} night orders per week**.", "",
           "### Policy scenarios over the four forecast weeks", "",
           md(scen.rename(columns={"scenario": "Scenario", "orders": "Night orders", "cm_before_store": "Margin/order before store (Rs)",
                                   "margin": "4-week night margin (Rs)"}),
              {"Night orders": "{:,.0f}", "Margin/order before store (Rs)": "{:.2f}", "4-week night margin (Rs)": "{:+,.0f}"}), "",
           "If every customer behaved like one group: that group's night orders in weeks 13-16 divided by its share of customers, times its margin per order. Weeks 13-16 are used because the novelty lift had mostly faded by then, so this is the steady-state effect.", "",
           "## B3. Night P&L under policy options (8 post-launch weeks)", "",
           md(pol, {"Night stores": "{:.0f}", "Margin now (Rs)": "{:+,.0f}", "Orders/store-night, fee for all": "{:.1f}",
                    "Break-even orders/store-night (fee)": "{:.1f}", "Fee for all, all stores (Rs)": "{:+,.0f}",
                    "Fee for all, 2 stores, 90% of orders kept (Rs)": "{:+,.0f}"}).replace("| nan ", "| ").replace(" nan |", "  |"), "",
           f"Fee for all and close Gurugram and Hyderabad nights, keep Bengaluru and Mumbai: **{close_two:+,.0f} Rs** over 8 weeks.", "",
           "Fee-for-all volumes = control-group night orders divided by the control share of each city's customers. "
           "The 2-store option assumes 90% of orders are kept with unchanged rider cost per order; this is an assumption for a pilot to test.", ""]
    (OUT / "bonus.md").write_text("\n".join(out))
    print("\n".join(out))


if __name__ == "__main__":
    main()
