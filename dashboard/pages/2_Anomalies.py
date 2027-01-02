import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DOCS = Path(__file__).resolve().parent.parent.parent / "docs"

st.set_page_config(page_title="FinOpsFlow | Anomalies", layout="wide")
st.title("Cost Anomaly Detection")
st.caption("Isolation Forest on daily cost per service, with a webhook alert when a spike is found. "
           "Run scripts\\detect_anomalies.py to refresh the results.")

scores_file = DOCS / "anomaly_scores.csv"
alerts_file = DOCS / "anomaly_alerts.json"
if not scores_file.exists() or not alerts_file.exists():
    st.error("No results yet. Run: python scripts\\detect_anomalies.py")
    st.stop()

scores = pd.read_csv(scores_file, parse_dates=["ChargeDate"])
meta = json.loads(alerts_file.read_text(encoding="utf-8"))
alerts = meta["alerts"]
threshold = meta["threshold"]

# ---------- KPI cards ----------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Service-days checked", f"{len(scores):,}")
k2.metric("Anomalies flagged", len(alerts))
k3.metric("Largest spike", f"{max(a['ratio'] for a in alerts):.1f}x normal" if alerts else "none")
k4.metric("Extra cost in spikes", f"${sum(a['extra_cost'] for a in alerts):,.0f}")

if alerts:
    st.error(alerts[0]["text"])
else:
    st.success("No anomalies found.")

# ---------- Service view ----------
services = sorted(scores["Service"].unique())
default_ix = 0
if alerts:
    first = f"{alerts[0]['provider']}: {alerts[0]['service']}"
    default_ix = services.index(first) if first in services else 0
selected = st.selectbox("Service", services, index=default_ix)
sub = scores[scores["Service"] == selected]

left, right = st.columns(2)

fig1 = px.line(sub, x="ChargeDate", y="EffectiveCost", title=f"Daily cost: {selected}")
hits = sub[sub["IsAnomaly"]]
if len(hits):
    fig1.add_trace(go.Scatter(x=hits["ChargeDate"], y=hits["EffectiveCost"], mode="markers",
                              marker={"size": 12, "color": "#E4572E"}, name="Anomaly"))
fig1.add_hline(y=float(sub["MedianCost"].iloc[0]), line_dash="dot",
               annotation_text="normal day (median)")
left.plotly_chart(fig1)

fig2 = px.line(sub, x="ChargeDate", y="AnomalyScore",
               title="Isolation Forest score (higher = more unusual)")
fig2.add_hline(y=threshold, line_dash="dash", line_color="#E4572E",
               annotation_text=f"alert threshold {threshold}")
right.plotly_chart(fig2)

# ---------- Heatmap ----------
pivot = scores.pivot(index="Service", columns="ChargeDate", values="AnomalyScore")
st.plotly_chart(px.imshow(pivot, aspect="auto", color_continuous_scale="Reds",
                          title="Anomaly score by service and day (one hot cell = one spike)"))

# ---------- Alerts ----------
st.subheader("Alerts")
if alerts:
    table = pd.DataFrame(alerts)[["date", "provider", "service", "cost", "normal_cost",
                                  "extra_cost", "ratio", "anomaly_score"]]
    st.dataframe(table, hide_index=True)
    for a in alerts:
        with st.expander(f"Resources behind the spike: {a['provider']} {a['service']} on {a['date']}"):
            st.dataframe(pd.DataFrame(a["top_resources"]), hide_index=True)
            st.caption("Webhook payload")
            st.code(json.dumps(a, indent=2), language="json")
else:
    st.write("No alerts.")

sent_file = DOCS / "alerts_sent.jsonl"
if sent_file.exists():
    st.subheader("Webhook log")
    log = [json.loads(line) for line in sent_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    st.dataframe(pd.DataFrame([{"service": x["payload"]["service"], "date": x["payload"]["date"],
                                "status": x["status"]} for x in log]), hide_index=True)

with st.expander("How detection works"):
    st.markdown(
        f"""
1. For each service, a day's cost is compared with that service's normal (median) day. This gives a **ratio**, and a **day-over-day change**.
2. An **Isolation Forest** scores every service-day from 0 to 1. Unusual points are isolated with fewer random splits, so they score higher.
3. An alert is raised when the score is at least **{threshold}** and the cost is at least **{meta['min_ratio']}x** a normal day. The second rule keeps tiny, harmless wobbles from triggering alerts.
4. For each alert, the resources behind the spike are listed, and the alert is sent to a webhook.
"""
    )