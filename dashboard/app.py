from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent / "finopsflow.duckdb"

st.set_page_config(page_title="FinOpsFlow", layout="wide")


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


by_service = load("SELECT * FROM daily_cost_by_service", "ChargeDate")
by_account = load("SELECT * FROM daily_cost_by_account", "ChargeDate")
monthly = load("SELECT * FROM monthly_cost_summary")
focus_rows = int(load("SELECT COUNT(*) AS n FROM focus_billing")["n"][0])

st.title("FinOpsFlow: Cloud Cost Intelligence")
st.caption("AWS and Azure billing normalized to the FOCUS standard. Source: dbt summary tables.")

# ---------- Sidebar ----------
st.sidebar.header("Filters")
providers = st.sidebar.multiselect("Cloud", ["AWS", "Azure"], default=["AWS", "Azure"])
all_cats = sorted(by_service["ServiceCategory"].unique())
cats = st.sidebar.multiselect("Service category", all_cats, default=all_cats)
cost_col = st.sidebar.radio("Cost type", ["EffectiveCost", "BilledCost"])
min_d = by_service["ChargeDate"].min().date()
max_d = by_service["ChargeDate"].max().date()
date_range = st.sidebar.date_input(
    "Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d
)

with st.sidebar.expander("Pipeline facts"):
    st.write(f"Rows in focus_billing: {focus_rows:,}")
    st.write(f"Period: {min_d} to {max_d}")
    st.write("Flow: Python, DuckDB, dbt (FOCUS), Streamlit")

if len(date_range) != 2:
    st.info("Pick an end date to continue.")
    st.stop()

start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
svc = by_service[
    by_service["ProviderName"].isin(providers)
    & by_service["ServiceCategory"].isin(cats)
    & by_service["ChargeDate"].between(start, end)
]
acct = by_account[
    by_account["ProviderName"].isin(providers)
    & by_account["ChargeDate"].between(start, end)
]
mon = monthly[
    monthly["ProviderName"].isin(providers) & monthly["ServiceCategory"].isin(cats)
]

if svc.empty:
    st.warning("No data for these filters.")
    st.stop()

# ---------- KPIs ----------
total_eff = svc["EffectiveCost"].sum()
total_billed = svc["BilledCost"].sum()
daily_total = svc.groupby("ChargeDate")[cost_col].sum()
peak_day = daily_total.idxmax()
median_day = daily_total.median()
peak_ratio = daily_total.max() / median_day if median_day else 0

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Effective cost", f"${total_eff:,.0f}")
k2.metric("Billed cost", f"${total_billed:,.0f}")
k3.metric("Discount savings", f"${total_billed - total_eff:,.0f}")
k4.metric("Charge lines", f"{int(svc['ChargeLines'].sum()):,}")
k5.metric("Peak cost day", peak_day.strftime("%d %b %Y"),
          f"${daily_total.max():,.0f}", delta_color="off")

peak_rows = svc[svc["ChargeDate"] == peak_day].groupby("ServiceName")[cost_col].sum()
top_service = peak_rows.idxmax()
top_share = 100 * peak_rows.max() / peak_rows.sum()
st.info(
    f"Insight: {peak_day:%d %b %Y} is the most expensive day at ${daily_total.max():,.0f}, "
    f"{peak_ratio:.1f}x the median day. {top_service} caused {top_share:.0f}% of that day's cost."
)

tab1, tab2, tab3 = st.tabs(["Overview", "Services", "Monthly"])

# ---------- Tab 1: Overview ----------
with tab1:
    left, right = st.columns(2)
    daily = svc.groupby(["ChargeDate", "ProviderName"], as_index=False)[cost_col].sum()
    left.plotly_chart(px.line(daily, x="ChargeDate", y=cost_col, color="ProviderName",
                              title="Daily cost by cloud"))
    cat = svc.groupby(["ServiceCategory", "ProviderName"], as_index=False)[cost_col].sum()
    right.plotly_chart(px.bar(cat, x="ServiceCategory", y=cost_col, color="ProviderName",
                              barmode="group", title="Cost by service category"))

    st.subheader("Top 10 cost days")
    top_days = daily_total.sort_values(ascending=False).head(10).reset_index()
    top_days.columns = ["Date", "Cost"]
    top_days["Times median day"] = (top_days["Cost"] / median_day).round(2)
    top_days["Date"] = top_days["Date"].dt.strftime("%Y-%m-%d")
    top_days["Cost"] = top_days["Cost"].round(0)
    st.dataframe(top_days, hide_index=True)

# ---------- Tab 2: Services ----------
with tab2:
    svc_daily = svc.groupby(["ChargeDate", "ServiceName"], as_index=False)[cost_col].sum()
    st.plotly_chart(px.line(svc_daily, x="ChargeDate", y=cost_col, color="ServiceName",
                            title="Daily cost by service (look for the spike)"))

    st.subheader("Cost and share by service")
    svc_tot = (
        svc.groupby(["ProviderName", "ServiceCategory", "ServiceName"], as_index=False)[cost_col]
        .sum()
        .sort_values(cost_col, ascending=False)
    )
    svc_tot["Share %"] = (100 * svc_tot[cost_col] / svc_tot[cost_col].sum()).round(2)
    svc_tot[cost_col] = svc_tot[cost_col].round(0)
    st.dataframe(svc_tot, hide_index=True)

    st.subheader("Top accounts")
    top_acct = (
        acct.groupby(["ProviderName", "BillingAccountId"], as_index=False)[["BilledCost", "EffectiveCost"]]
        .sum()
        .sort_values("EffectiveCost", ascending=False)
    )
    top_acct[["BilledCost", "EffectiveCost"]] = top_acct[["BilledCost", "EffectiveCost"]].round(2)
    st.dataframe(top_acct, hide_index=True)

# ---------- Tab 3: Monthly ----------
with tab3:
    st.caption("Monthly view ignores the date filter. It uses the monthly_cost_summary table.")
    m = mon.groupby(["ChargeMonth", "ProviderName", "ServiceCategory"], as_index=False)[cost_col].sum()
    st.plotly_chart(px.bar(m, x="ChargeMonth", y=cost_col, color="ServiceCategory",
                           facet_col="ProviderName", title="Monthly cost by service category"))

    st.subheader("Monthly summary table")
    st.caption("PctOfMonth is each category's share of that month's EffectiveCost across both clouds.")
    show = mon[["ChargeMonth", "ProviderName", "ServiceCategory", cost_col, "PctOfMonth"]].copy()
    show[cost_col] = show[cost_col].round(0)
    st.dataframe(show, hide_index=True)

st.caption("Data checked by 21 dbt tests | 10 million billing rows | Synthetic data")