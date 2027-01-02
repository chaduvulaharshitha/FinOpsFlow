from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent.parent / "finopsflow.duckdb"

st.set_page_config(page_title="FinOpsFlow | Unit Economics", layout="wide")


@st.cache_data
def load(sql, date_col=None):
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        df = con.execute(sql).df()
    finally:
        con.close()
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col])
    return df


tier = load("SELECT * FROM cost_per_user_by_tier", "ChargeDate")
unit = load("SELECT * FROM unit_economics_daily", "ChargeDate")
alloc = load("SELECT * FROM allocated_cost_daily", "ChargeDate")
svc = load("SELECT * FROM daily_cost_by_service", "ChargeDate")
policy = load("SELECT BusinessUnit, PctCostedToUsers, Rationale FROM allocation_policy")

TIER_ORDER = ["Free", "Standard", "Premium"]

st.title("Unit Economics: what does one user cost?")
st.caption("Cloud cost allocated to plan tiers by API usage. Source: dbt tables allocated_cost_daily and cost_per_user_by_tier.")

# ---------- Sidebar ----------
st.sidebar.header("Filters")
min_d = tier["ChargeDate"].min().date()
max_d = tier["ChargeDate"].max().date()
date_range = st.sidebar.date_input(
    "Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d
)
tiers_sel = st.sidebar.multiselect("Plan tiers (charts)", TIER_ORDER, default=TIER_ORDER)

if len(date_range) != 2:
    st.info("Pick an end date to continue.")
    st.stop()

start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
t_date = tier[tier["ChargeDate"].between(start, end)]
t_sel = t_date[t_date["PlanTier"].isin(tiers_sel)]
u_date = unit[unit["ChargeDate"].between(start, end)]
a_date = alloc[alloc["ChargeDate"].between(start, end)]

if t_date.empty:
    st.warning("No data for this date range.")
    st.stop()


# ---------- KPI cards ----------
def avg_cost_per_user(name):
    d = t_date[t_date["PlanTier"] == name]
    return d["AllocatedCost"].sum() / d["ActiveUsers"].sum() if len(d) else 0.0


free = avg_cost_per_user("Free")
standard = avg_cost_per_user("Standard")
premium = avg_cost_per_user("Premium")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Free user / day", f"${free:,.2f}")
k2.metric("Standard user / day", f"${standard:,.2f}")
k3.metric("Premium user / day", f"${premium:,.2f}")
k4.metric("Premium vs Free", f"{premium / free:.1f}x" if free else "n/a")

jumps = u_date.dropna(subset=["PctVsPrev7Days"])
if len(jumps):
    worst = jumps.loc[jumps["PctVsPrev7Days"].idxmax()]
    k5.metric("Biggest jump vs prior 7 days", f"{worst['PctVsPrev7Days']:+.0f}%",
              worst["ChargeDate"].strftime("%d %b %Y"), delta_color="off")
else:
    k5.metric("Biggest jump vs prior 7 days", "n/a")

prem_days = t_date[t_date["PlanTier"] == "Premium"]
prem_median = prem_days["CostPerUser"].median() if len(prem_days) else 0
if len(prem_days):
    top_day = prem_days.loc[prem_days["CostPerUser"].idxmax()]
    st.info(
        f"Insight: a Premium user cost the most on {top_day['ChargeDate']:%d %b %Y}: "
        f"${top_day['CostPerUser']:.2f}, {top_day['CostPerUser'] / prem_median:.1f}x the median day "
        f"(${prem_median:.2f})."
    )

tab1, tab2, tab3 = st.tabs(["Cost per user", "Waterfalls", "Method"])

# ---------- Tab 1: Cost per user ----------
with tab1:
    left, right = st.columns(2)
    left.plotly_chart(px.line(
        t_sel, x="ChargeDate", y="CostPerUser", color="PlanTier",
        category_orders={"PlanTier": TIER_ORDER},
        title="Cost per user per day, by plan tier"))

    agg = t_sel.groupby("PlanTier", as_index=False)[["AllocatedCost", "ActiveUsers"]].sum()
    agg["CostPerUser"] = agg["AllocatedCost"] / agg["ActiveUsers"]
    right.plotly_chart(px.bar(
        agg, x="PlanTier", y="CostPerUser", text=agg["CostPerUser"].round(2),
        category_orders={"PlanTier": TIER_ORDER},
        title="Average cost per user per day"))

    st.plotly_chart(px.line(
        u_date, x="ChargeDate", y=["CostPerUser", "Prev7DayAvgCostPerUser"],
        title="All users: cost per user vs the previous 7-day average"))

    if len(prem_days):
        st.subheader("Top 10 most expensive days per Premium user")
        top10 = prem_days.sort_values("CostPerUser", ascending=False).head(10)[
            ["ChargeDate", "ActiveUsers", "AllocatedCost", "CostPerUser"]].copy()
        top10["Times median"] = (top10["CostPerUser"] / prem_median).round(2)
        top10["ChargeDate"] = top10["ChargeDate"].dt.strftime("%Y-%m-%d")
        top10["AllocatedCost"] = top10["AllocatedCost"].round(0)
        top10["CostPerUser"] = top10["CostPerUser"].round(2)
        st.dataframe(top10, hide_index=True)


# ---------- Waterfall helper ----------
def waterfall(labels, values, measures, title, div, suffix):
    texts = [f"{'-' if v < 0 else ''}${abs(v) / div:,.2f}{suffix}" for v in values]
    fig = go.Figure(go.Waterfall(
        x=labels, y=values, measure=measures, text=texts, textposition="outside",
        connector={"line": {"color": "#8899aa"}},
        increasing={"marker": {"color": "#00A6A6"}},
        decreasing={"marker": {"color": "#E4572E"}},
        totals={"marker": {"color": "#12355B"}},
    ))
    fig.update_layout(title=title, showlegend=False, yaxis_title="EffectiveCost (USD)")
    fig.update_xaxes(tickangle=-25)
    return fig


# ---------- Tab 2: Waterfalls ----------
with tab2:
    c1, c2 = st.columns(2)

    by_bu = a_date.groupby("BusinessUnit")[["EffectiveCost", "UserFacingCost"]].sum()
    labels1, values1, measures1 = ["Total cloud spend"], [by_bu["EffectiveCost"].sum()], ["absolute"]
    for bu, row in by_bu.iterrows():
        held_back = row["EffectiveCost"] - row["UserFacingCost"]
        if held_back > 0.5:
            labels1.append(f"{bu}: not charged to users")
            values1.append(-held_back)
            measures1.append("relative")
    labels1.append("Cost charged to users")
    values1.append(by_bu["UserFacingCost"].sum())
    measures1.append("total")
    c1.plotly_chart(waterfall(labels1, values1, measures1,
                              "1. From the cloud bill to cost charged to users", 1e6, "M"))

    by_tier = t_date.groupby("PlanTier")["AllocatedCost"].sum()
    order = [x for x in TIER_ORDER if x in by_tier.index]
    labels2 = order + ["Cost charged to users"]
    values2 = [by_tier[x] for x in order] + [by_tier.sum()]
    measures2 = ["relative"] * len(order) + ["total"]
    c2.plotly_chart(waterfall(labels2, values2, measures2,
                              "2. How that cost is split across plan tiers", 1e6, "M"))

    st.subheader("3. What changed on a chosen day? (anomaly waterfall)")
    day_totals = svc.groupby("ChargeDate")["EffectiveCost"].sum()
    chosen = st.date_input("Day to explain", value=day_totals.idxmax().date(),
                           min_value=min_d, max_value=max_d, key="explain_day")
    day_ts = pd.Timestamp(chosen)
    prior = svc[(svc["ChargeDate"] >= day_ts - pd.Timedelta(days=7)) & (svc["ChargeDate"] < day_ts)]
    if prior.empty:
        st.warning("Pick a later day, so there is a previous week to compare with.")
    else:
        keys = ["ProviderName", "ServiceName"]
        base = prior.groupby(keys)["EffectiveCost"].sum() / prior["ChargeDate"].nunique()
        today = svc[svc["ChargeDate"] == day_ts].groupby(keys)["EffectiveCost"].sum()
        diff = today.sub(base, fill_value=0)
        diff = diff.reindex(diff.abs().sort_values(ascending=False).index)
        top = diff.head(6)
        other = diff.iloc[6:].sum()
        labels3 = (["Previous 7-day average"] + [f"{p}: {s}" for p, s in top.index]
                   + ["All other services", f"{chosen:%d %b %Y}"])
        values3 = [base.sum()] + list(top.values) + [other, today.sum()]
        measures3 = ["absolute"] + ["relative"] * (len(top) + 1) + ["total"]
        st.plotly_chart(waterfall(labels3, values3, measures3,
                                  "Daily cost: previous 7-day average to the chosen day", 1e3, "k"))
        lead = top.index[0]
        st.info(f"Insight: {lead[0]} {lead[1]} changed by ${top.iloc[0]:,.0f} against its previous "
                f"7-day average, the largest move on {chosen:%d %b %Y}.")

# ---------- Tab 3: Method ----------
with tab3:
    st.markdown(
        """
**How cost per user is calculated**

1. **Cost pools.** Each business unit's daily cost is multiplied by the percentage in the allocation policy below. This gives the cost charged to users.
2. **Split by usage.** Each day, the charged cost is divided across Free, Standard and Premium by their share of API calls, because calls are what consume compute and database time.
3. **Cost per user.** A tier's allocated cost is divided by its active users.

The Data Platform percentage is an assumption. Changing it moves the level of cost per user, but not the ratio between tiers (see docs/sensitivity_report.txt).
"""
    )
    st.dataframe(policy, hide_index=True)

st.caption("Data checked by dbt tests | Synthetic data | Allocation policy is editable in the dbt seed allocation_policy")