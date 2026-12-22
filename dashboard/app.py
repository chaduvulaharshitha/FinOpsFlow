from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent / "finopsflow.duckdb"

st.set_page_config(page_title="FinOpsFlow", layout="wide")


@st.cache_data
def load(sql):
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        df = con.execute(sql).df()
    finally:
        con.close()
    df["ChargeDate"] = pd.to_datetime(df["ChargeDate"])
    return df


by_service = load("SELECT * FROM daily_cost_by_service")
by_account = load("SELECT * FROM daily_cost_by_account")

st.title("FinOpsFlow: Cloud Cost Intelligence")
st.caption("AWS and Azure billing normalized to the FOCUS standard. Source: dbt summary tables.")

# ---------- Sidebar filters ----------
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

if svc.empty:
    st.warning("No data for these filters.")
    st.stop()

# ---------- KPI cards ----------
total_eff = svc["EffectiveCost"].sum()
total_billed = svc["BilledCost"].sum()
saving = total_billed - total_eff
daily_total = svc.groupby("ChargeDate")[cost_col].sum()
peak_day = daily_total.idxmax()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Effective cost", f"${total_eff:,.0f}")
k2.metric("Billed cost", f"${total_billed:,.0f}")
k3.metric("Discount savings", f"${saving:,.0f}")
k4.metric("Charge lines", f"{int(svc['ChargeLines'].sum()):,}")
k5.metric("Peak cost day", peak_day.strftime("%d %b %Y"),
          f"${daily_total.max():,.0f}", delta_color="off")

# ---------- Charts ----------
left, right = st.columns(2)

daily = svc.groupby(["ChargeDate", "ProviderName"], as_index=False)[cost_col].sum()
fig1 = px.line(daily, x="ChargeDate", y=cost_col, color="ProviderName",
               title="Daily cost by cloud")
left.plotly_chart(fig1)

cat = svc.groupby(["ServiceCategory", "ProviderName"], as_index=False)[cost_col].sum()
fig2 = px.bar(cat, x="ServiceCategory", y=cost_col, color="ProviderName",
              barmode="group", title="Cost by service category")
right.plotly_chart(fig2)

svc_daily = svc.groupby(["ChargeDate", "ServiceName"], as_index=False)[cost_col].sum()
fig3 = px.line(svc_daily, x="ChargeDate", y=cost_col, color="ServiceName",
               title="Daily cost by service (look for the spike)")
st.plotly_chart(fig3)

# ---------- Table ----------
st.subheader("Top accounts (all service categories)")
top = (
    acct.groupby(["ProviderName", "BillingAccountId"], as_index=False)[["BilledCost", "EffectiveCost"]]
    .sum()
    .sort_values("EffectiveCost", ascending=False)
)
top[["BilledCost", "EffectiveCost"]] = top[["BilledCost", "EffectiveCost"]].round(2)
st.dataframe(top)