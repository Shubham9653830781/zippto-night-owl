"""Zippto Night Owl - live dashboard (requirement M5).

Run locally:   streamlit run app/dashboard.py
On Streamlit Community Cloud the app builds its own data on first start: it downloads the
raw dataset from the public release and runs the same SQL pipeline as the report
(src/run_pipeline.py), so every number here comes from the same queries as the report.

Metrics (delivered orders only):
  Orders          number of delivered orders
  GMV             sum of order GMV (before refunds and discounts)
  AOV             GMV / orders
  Margin / order  contribution margin per order, as built in sql/02_unit_economics.sql
                  (night orders carry their share of the Rs 2,300 store-night cost)
  Repeat rate     of customers with >= 1 order in the current filter, the share with >= 2
  On-time %       delivered within the promised minutes
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
sys.path.insert(0, str(ROOT / "src"))

st.set_page_config(page_title="Zippto Night Owl dashboard", page_icon="🌙", layout="wide")

# fixed colours: each entity keeps its colour whatever the filter (palette slots 1-4)
CITY_COLORS = {"Bengaluru": "#257de0", "Mumbai": "#f47230", "Gurugram": "#00b894", "Hyderabad": "#f2a600"}
GROUP_COLORS = {"control": "#257de0", "free_delivery": "#f47230"}
GROUP_LABELS = {"control": "Control (Rs 25 night fee)", "free_delivery": "Free delivery (Rs 0)"}
BAND_ORDER = ["1 Night (00-04)", "2 Morning (06-12)", "3 Afternoon (12-17)", "4 Evening (17-22)", "5 Late (22-24)"]
NIGHT_COLOR, DAY_COLOR = "#f47230", "#257de0"
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
SURFACE = "#0e1117"  # dark page background (.streamlit/config.toml); marker rings and tooltips use it


# ------------------------------------------------------------------ data
@st.cache_resource(show_spinner="Building the data from the raw files (first start only, about a minute)...")
def build_data_if_missing() -> bool:
    if not (CLEAN / "order_economics.parquet").exists():
        import download_data
        import run_pipeline
        if not (ROOT / "data" / "raw" / "orders.csv").exists():
            download_data.main()
        run_pipeline.main()
    return True


def to_float(df: pd.DataFrame) -> pd.DataFrame:
    """DuckDB writes some cost columns as DECIMAL; pandas reads those as Python Decimal objects,
    which cannot be mixed with floats. Convert every such column to float."""
    from decimal import Decimal
    for col in df.columns:
        if df[col].dtype == object and df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = df[col].astype(float)
    return df


@st.cache_data(show_spinner=False)
def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    oe = to_float(pd.read_parquet(CLEAN / "order_economics.parquet"))
    stores = pd.read_parquet(CLEAN / "stores.parquet")
    oe["band"] = oe.hour_band.str[2:]
    oe["week_start"] = pd.to_datetime("2026-08-03") + pd.to_timedelta((oe.week_num - 1) * 7, unit="D")
    return oe, stores


def kpis(df: pd.DataFrame) -> dict:
    n = len(df)
    if n == 0:
        return {k: float("nan") for k in ["orders", "gmv", "aov", "margin", "repeat", "ontime"]}
    per_cust = df.groupby("customer_id").size()
    return {
        "orders": n,
        "gmv": df.gmv.sum(),
        "aov": df.gmv.sum() / n,
        "margin": df.contribution_margin.mean(),
        "repeat": 100 * (per_cust >= 2).mean(),
        "ontime": 100 * df.on_time.mean(),
    }


def kpi_table(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = df.groupby(by, observed=True)
    out = pd.DataFrame({
        "Orders": g.size(),
        "GMV (Rs)": g.gmv.sum(),
        "AOV (Rs)": g.gmv.sum() / g.size(),
        "Margin / order (Rs)": g.contribution_margin.mean(),
        "Margin total (Rs)": g.contribution_margin.sum(),
        "On-time %": 100 * g.on_time.mean(),
    })
    cust = df.groupby(by + ["customer_id"], observed=True).size().reset_index(name="n")
    out["Repeat rate %"] = 100 * cust.assign(rep=cust.n >= 2).groupby(by, observed=True).rep.mean()
    return out.reset_index()


def money(v: float) -> str:
    if pd.isna(v):
        return "-"
    if abs(v) >= 1e7:
        return f"₹{v / 1e7:,.2f} cr"
    if abs(v) >= 1e5:
        return f"₹{v / 1e5:,.2f} L"
    return f"₹{v:,.0f}"


def signed(v: float) -> str:
    """+₹83.98 / −₹24.36"""
    return f"{'+' if v >= 0 else '−'}₹{abs(v):,.2f}"


TABLE_FORMAT = {"Orders": "{:,.0f}", "GMV (Rs)": "{:,.0f}", "AOV (Rs)": "{:,.2f}", "Margin / order (Rs)": "{:+,.2f}",
                "Margin total (Rs)": "{:+,.0f}", "On-time %": "{:.1f}", "Repeat rate %": "{:.1f}"}


def style_fig(fig, height=360):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=1.08, x=0, title=None), hoverlabel=dict(bgcolor=SURFACE, font_color="#fafafa"),
                      font=dict(family="sans-serif", size=13, color="#e6e6e6"))
    fig.update_xaxes(showgrid=False, linecolor="#4a4e57")
    fig.update_yaxes(gridcolor="#2c2f36", zerolinecolor="#6b7080")
    return fig


# ------------------------------------------------------------------ app
build_data_if_missing()
oe, stores = load()

st.title("🌙 Zippto Night Owl: are late-night orders making or losing money?")
st.caption("16 weeks of delivered orders (3 Aug - 22 Nov 2026). Night service and the free-delivery experiment "
           "started Mon 28 Sep (week 9). All times IST. Same data and SQL as the report: "
           "[github.com/Shubham9653830781/zippto-night-owl](https://github.com/Shubham9653830781/zippto-night-owl)")

BANDS = [b[2:] for b in BAND_ORDER]
DEFAULTS = {"f_city": CITIES, "f_band": BANDS, "f_week": (1, 16), "f_group": list(GROUP_LABELS)}
for key, val in DEFAULTS.items():
    st.session_state.setdefault(key, val)


def quick_view(**vals):
    for key, val in {**DEFAULTS, **vals}.items():
        st.session_state[key] = val


with st.sidebar:
    st.header("Filters")
    city = st.multiselect("City", CITIES, key="f_city")
    bands = st.multiselect("Hour band", BANDS, key="f_band")
    weeks = st.slider("Week", 1, 16, key="f_week", help="Weeks 1-8 = before night launch, 9-16 = after")
    groups = st.multiselect("Experiment group", list(GROUP_LABELS), key="f_group",
                            format_func=lambda g: GROUP_LABELS[g])
    st.divider()
    st.markdown("**Quick views**")
    st.button("Night orders after launch", on_click=quick_view, kwargs={"f_band": [BANDS[0]], "f_week": (9, 16)},
              help="Night only, weeks 9-16: the report's night margin of -₹24.36 per order", width="stretch")
    st.button("Day orders after launch", on_click=quick_view, kwargs={"f_band": BANDS[1:], "f_week": (9, 16)},
              width="stretch")
    st.button("Reset all filters", on_click=quick_view, width="stretch")

f = oe[oe.city.isin(city) & oe.band.isin(bands) & oe.week_num.between(*weeks) & oe.experiment_group.isin(groups)]

if f.empty:
    st.warning("No orders match these filters.")
    st.stop()

# KPI row
k = kpis(f)
c = st.columns(6)
c[0].metric("Orders", f"{k['orders']:,}")
c[1].metric("GMV", money(k["gmv"]))
c[2].metric("AOV", f"₹{k['aov']:,.2f}")
c[3].metric("Margin / order", signed(k["margin"]),
            help="Contribution margin: 22% x (GMV - refund - discount) + delivery fee - rider - packaging - night store cost")
c[4].metric("Repeat rate", f"{k['repeat']:.1f}%", help="Of customers with at least 1 order in this filter, the share with 2 or more")
c[5].metric("On-time", f"{k['ontime']:.1f}%")

tab_over, tab_drill, tab_econ, tab_exp, tab_def = st.tabs(
    ["Overview", "Drill-down", "Night economics", "Experiment", "Definitions"])

# ---------------- overview
with tab_over:
    metric = st.radio("Metric", ["Orders", "GMV (Rs)", "AOV (Rs)", "Margin / order (Rs)", "Repeat rate %", "On-time %"],
                      horizontal=True, key="metric")
    left, right = st.columns([3, 2])
    wk = kpi_table(f.assign(period=f.is_night.map({True: "Night (00-04)", False: "Day (06-24)"})), ["week_num", "period"])
    fig = px.line(wk, x="week_num", y=metric, color="period", markers=True,
                  color_discrete_map={"Night (00-04)": NIGHT_COLOR, "Day (06-24)": DAY_COLOR},
                  title=f"{metric} by week, night vs day")
    if weeks[0] <= 8 < weeks[1]:
        fig.add_vline(x=8.5, line_dash="dot", line_color="#8a8f98")
        fig.add_annotation(x=8.5, y=1, yref="paper", text=" night launch", showarrow=False, xanchor="left",
                           font=dict(color="#a8adb5"))
    fig.update_traces(line_width=2, marker_size=8, marker_line=dict(color=SURFACE, width=2))
    fig.update_xaxes(title="Week", dtick=1, range=[weeks[0] - 0.5, weeks[1] + 0.5])
    left.plotly_chart(style_fig(fig), width="stretch")

    by_band = kpi_table(f, ["hour_band"])
    by_band["band"] = by_band.hour_band.str[2:]
    fig = px.bar(by_band, x="band", y=metric, title=f"{metric} by hour band",
                 color=by_band.hour_band.str.startswith("1").map({True: "Night", False: "Day"}),
                 color_discrete_map={"Night": NIGHT_COLOR, "Day": DAY_COLOR}, text_auto=".3s")
    fig.update_layout(showlegend=False)
    fig.update_xaxes(title=None)
    right.plotly_chart(style_fig(fig), width="stretch")

    by_city = kpi_table(f, ["city"])
    fig = px.bar(by_city, x="city", y=metric, color="city", color_discrete_map=CITY_COLORS,
                 title=f"{metric} by city", text_auto=".3s", category_orders={"city": CITIES})
    fig.update_layout(showlegend=False)
    fig.update_xaxes(title=None)
    st.plotly_chart(style_fig(fig, 320), width="stretch")

# ---------------- drill-down: city -> store -> day
with tab_drill:
    st.markdown("Pick a city to see its stores, then a store to see it day by day. "
                "Every level uses the filters on the left.")
    lvl1 = kpi_table(f, ["city"])
    st.dataframe(lvl1.style.format(TABLE_FORMAT), width="stretch", hide_index=True)
    pick_city = st.selectbox("Drill into city", [c for c in CITIES if c in set(f.city)])
    fc = f[f.city == pick_city]
    lvl2 = kpi_table(fc, ["store_id"])
    lvl2 = lvl2.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    st.markdown(f"**{pick_city}: stores**")
    st.dataframe(lvl2.style.format(TABLE_FORMAT), width="stretch", hide_index=True)
    pick_store = st.selectbox("Drill into store", sorted(fc.store_id.unique()))
    fs = fc[fc.store_id == pick_store]
    lvl3 = kpi_table(fs.assign(period=fs.is_night.map({True: "Night", False: "Day"})), ["order_date", "period"])
    fig = px.bar(lvl3, x="order_date", y="Margin total (Rs)", color="period",
                 color_discrete_map={"Night": NIGHT_COLOR, "Day": DAY_COLOR},
                 title=f"{pick_store}: contribution margin per day, night vs day")
    fig.update_xaxes(title=None)
    st.plotly_chart(style_fig(fig, 320), width="stretch")
    with st.expander(f"{pick_store}: daily table"):
        st.dataframe(lvl3.style.format(TABLE_FORMAT), width="stretch", hide_index=True)

# ---------------- night economics: margin build-up
with tab_econ:
    st.markdown("Where each rupee goes, per delivered order, for the orders in the current filter.")
    parts = f.assign(period=f.is_night.map({True: "Night (00-04)", False: "Day (06-24)"})).groupby("period").agg(
        net_revenue=("net_revenue", "mean"), rider=("rider_cost", "mean"), packaging=("packaging_cost", "mean"),
        store=("store_cost", "mean"), cm=("contribution_margin", "mean"), orders=("order_id", "size"))
    cols = st.columns(len(parts))
    for col, (period, r) in zip(cols, parts.iterrows()):
        fig = go.Figure(go.Waterfall(
            x=["Net revenue", "Rider", "Packaging", "Night store", "Margin"],
            measure=["relative", "relative", "relative", "relative", "total"],
            y=[r.net_revenue, -r.rider, -r.packaging, -r.store, 0],
            text=[f"{r.net_revenue:.0f}"] + [f"{-v:.0f}" if abs(v) >= 0.5 else "" for v in (r.rider, r.packaging, r.store)]
                 + [f"{r.cm:+.1f}"],
            textposition="outside",
            increasing=dict(marker_color="#257de0"), decreasing=dict(marker_color="#6b7080"),
            totals=dict(marker_color="#f47230" if r.cm < 0 else "#257de0"), connector=dict(line=dict(color="#4a4e57"))))
        fig.update_layout(title=f"{period}: {signed(r.cm)} per order ({r.orders:,.0f} orders)", showlegend=False)
        col.plotly_chart(style_fig(fig, 380), width="stretch")
    night = f[f.is_night]
    if len(night):
        sn = night.groupby(["store_id", "order_date"]).size()
        cm_before = (night.net_revenue - night.rider_cost - night.packaging_cost).mean()
        a, b, cc = st.columns(3)
        a.metric("Night orders per store-night", f"{sn.mean():.1f}")
        b.metric("Break-even orders per store-night", f"{2300 / cm_before:.1f}",
                 help="Rs 2,300 / margin per night order before store cost")
        cc.metric("Night margin before store cost", signed(cm_before))

# ---------------- experiment
with tab_exp:
    st.markdown("Post-launch weeks only (the experiment ran weeks 9-16). Intention-to-treat: every assigned customer "
                "counts, including those who never ordered. Full statistics (tests, CIs) are in the report.")
    cust = to_float(pd.read_parquet(CLEAN / "exp_customers.parquet"))
    cust = cust[cust.city.isin(city) & cust.experiment_group.isin(groups)]
    post = f[f.is_post_launch]
    g = cust.groupby("experiment_group").agg(customers=("customer_id", "size"),
                                             night_conv=("night_converted", "mean"),
                                             night_orders=("night_orders", "mean"),
                                             margin=("total_cm_before_store", "mean"))
    show = g.rename(index=GROUP_LABELS).rename(columns={
        "customers": "Customers", "night_conv": "Night conversion", "night_orders": "Night orders / customer",
        "margin": "Margin / customer, before store cost (Rs)"})
    st.dataframe(show.style.format({"Customers": "{:,.0f}", "Night conversion": "{:.1%}",
                                    "Night orders / customer": "{:.3f}",
                                    "Margin / customer, before store cost (Rs)": "{:,.2f}"}),
                 width="stretch")
    wk_g = post[post.is_night].groupby(["week_num", "experiment_group"]).size().reset_index(name="orders")
    wk_g = wk_g.merge(cust.groupby("experiment_group").size().rename("n").reset_index(), on="experiment_group")
    wk_g["Night orders per 100 customers"] = 100 * wk_g.orders / wk_g.n
    wk_g["Group"] = wk_g.experiment_group.map(GROUP_LABELS)
    if len(wk_g):
        fig = px.line(wk_g, x="week_num", y="Night orders per 100 customers", color="Group", markers=True,
                      color_discrete_map={GROUP_LABELS[k]: v for k, v in GROUP_COLORS.items()},
                      title="Novelty check: the free-delivery lift shrinks week by week")
        fig.update_traces(line_width=2, marker_size=8, marker_line=dict(color=SURFACE, width=2))
        fig.update_xaxes(title="Week", dtick=1)
        st.plotly_chart(style_fig(fig), width="stretch")
    else:
        st.info("Include night hours and weeks 9-16 in the filters to see the experiment trend.")

# ---------------- definitions
with tab_def:
    st.markdown("""
| Metric | Definition |
|---|---|
| Orders | Delivered orders (cancelled orders excluded; refunds attached to their order, not counted as orders) |
| GMV | Sum of order value before refunds and discounts |
| AOV | GMV / orders |
| Margin / order | 22% x (GMV - refund - discount) + delivery fee - rider cost (by hour) - Rs 7 packaging - night store cost (Rs 2,300 per store-night spread over that store-night's orders) |
| Repeat rate | Of customers with at least one order in the current filter, the share with two or more |
| On-time % | Delivered within the promised minutes |
| Hour bands | Night 00-04, Morning 06-12, Afternoon 12-17, Evening 17-22, Late 22-24 (no orders 04-06) |
| Weeks | Week 1 starts Mon 3 Aug 2026; night launch and experiment start in week 9 (28 Sep) |

Data cleaning (test orders, 13 city spellings, UTC/IST, three kinds of duplicates, refunds as negative rows) is in
`sql/01_clean.sql`; margin in `sql/02_unit_economics.sql`; experiment in `sql/03_experiment.sql` and `src/experiment.py`.
""")
