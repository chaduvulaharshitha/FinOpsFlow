import argparse
import json
import os
import urllib.error
import urllib.request
from datetime import datetime

import duckdb
import pandas as pd
from sklearn.ensemble import IsolationForest

DB = "finopsflow.duckdb"
THRESHOLD = 0.6      # anomaly score at or above this counts as unusual
MIN_RATIO = 1.5      # and the day must cost at least 1.5x the service's normal day
DEFAULT_WEBHOOK = "http://127.0.0.1:8000/alert"
PLANTED = ("AWS: AmazonEC2", "2026-10-16")   # the spike planted by generate_data.py

parser = argparse.ArgumentParser()
parser.add_argument("--webhook", default=os.environ.get("FINOPS_WEBHOOK_URL", DEFAULT_WEBHOOK))
parser.add_argument("--no-webhook", action="store_true", help="detect only, do not send alerts")
args = parser.parse_args()

# ---------- 1. Load daily cost per service ----------
con = duckdb.connect(DB, read_only=True)
df = con.execute("""
    SELECT ChargeDate, ProviderName, ServiceName, SUM(EffectiveCost) AS EffectiveCost
    FROM daily_cost_by_service
    GROUP BY 1, 2, 3
    ORDER BY 2, 3, 1
""").df()
df["ChargeDate"] = pd.to_datetime(df["ChargeDate"])
df["Service"] = df["ProviderName"] + ": " + df["ServiceName"]
print(f"Loaded {len(df)} service-days ({df['Service'].nunique()} services)")

# ---------- 2. Features ----------
df["MedianCost"] = df.groupby("Service")["EffectiveCost"].transform("median")
df["Ratio"] = df["EffectiveCost"] / df["MedianCost"]
df["DayOverDay"] = df.groupby("Service")["EffectiveCost"].pct_change().fillna(0)

# ---------- 3. Isolation Forest ----------
features = df[["Ratio", "DayOverDay"]]
model = IsolationForest(n_estimators=200, contamination="auto", random_state=42)
model.fit(features)
df["AnomalyScore"] = -model.score_samples(features)
df["IsAnomaly"] = (df["AnomalyScore"] >= THRESHOLD) & (df["Ratio"] >= MIN_RATIO)

print("\nAnomaly score of normal rows: median %.2f, 99th percentile %.2f"
      % (df["AnomalyScore"].median(), df["AnomalyScore"].quantile(0.99)))
print("Threshold tuning (rows flagged):")
print(f"   {'Score threshold':<18}{'By score alone':>16}{'After cost guardrail':>22}")
for th in [0.5, 0.55, 0.6, 0.7, 0.8]:
    by_score = int((df["AnomalyScore"] >= th).sum())
    both = int(((df["AnomalyScore"] >= th) & (df["Ratio"] >= MIN_RATIO)).sum())
    mark = "   <- used" if th == THRESHOLD else ""
    print(f"   {th:<18}{by_score:>16}{both:>22}{mark}")

# ---------- 4. Build alerts with the resources behind each spike ----------
DRILL = """
    SELECT ResourceId, SUM(EffectiveCost) AS cost, COUNT(*) AS lines
    FROM focus_billing
    WHERE ProviderName = ? AND ServiceName = ? AND CAST(ChargePeriodStart AS DATE) = ?
    GROUP BY ResourceId
    ORDER BY cost DESC
    LIMIT 5
"""
alerts = []
flagged = df[df["IsAnomaly"]].sort_values("AnomalyScore", ascending=False)
for _, r in flagged.iterrows():
    top = con.execute(DRILL, [r["ProviderName"], r["ServiceName"], r["ChargeDate"].date()]).fetchall()
    day = r["ChargeDate"].strftime("%Y-%m-%d")
    alerts.append({
        "alert": "cloud_cost_spike",
        "text": (f"ALERT: {r['Service']} cost on {day} is {r['Ratio']:.1f}x normal "
                 f"(${r['EffectiveCost']:,.0f} vs ${r['MedianCost']:,.0f})"),
        "provider": r["ProviderName"],
        "service": r["ServiceName"],
        "date": day,
        "cost": round(float(r["EffectiveCost"]), 2),
        "normal_cost": round(float(r["MedianCost"]), 2),
        "extra_cost": round(float(r["EffectiveCost"] - r["MedianCost"]), 2),
        "ratio": round(float(r["Ratio"]), 2),
        "anomaly_score": round(float(r["AnomalyScore"]), 3),
        "top_resources": [{"resource_id": a, "cost": round(float(b), 2), "charge_lines": int(c)}
                          for a, b, c in top],
        "detected_at": datetime.now().isoformat(timespec="seconds"),
    })
con.close()

print(f"\nAnomalies found: {len(alerts)}")
for a in alerts:
    print("  ", a["text"])
    print("      score %.3f | extra cost $%s" % (a["anomaly_score"], f"{a['extra_cost']:,.0f}"))
    print("      top resources:", ", ".join(f"{x['resource_id']} (${x['cost']:,.0f})" for x in a["top_resources"][:3]))

# ---------- 5. Check against the planted spike ----------
hit = any(a["provider"] + ": " + a["service"] == PLANTED[0] and a["date"] == PLANTED[1] for a in alerts)
false_alarms = len(alerts) - (1 if hit else 0)
print(f"\nPlanted spike {PLANTED[0]} on {PLANTED[1]} detected: {'YES' if hit else 'NO'}")
print(f"False alarms: {false_alarms}")

# ---------- 6. Save results ----------
os.makedirs("docs", exist_ok=True)
df.to_csv("docs/anomaly_scores.csv", index=False)
with open("docs/anomaly_alerts.json", "w", encoding="utf-8") as f:
    json.dump({"generated_at": datetime.now().isoformat(timespec="seconds"),
               "threshold": THRESHOLD, "min_ratio": MIN_RATIO, "alerts": alerts}, f, indent=2)
print("\nSaved docs/anomaly_scores.csv and docs/anomaly_alerts.json")

# ---------- 7. Send the webhook ----------
def send(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return f"delivered (HTTP {resp.status})"
    except (urllib.error.URLError, OSError) as exc:
        return f"NOT delivered ({exc})"


if args.no_webhook or not alerts:
    print("Webhook: skipped")
else:
    print(f"\nSending {len(alerts)} alert(s) to {args.webhook}")
    with open("docs/alerts_sent.jsonl", "a", encoding="utf-8") as log:
        for a in alerts:
            status = send(args.webhook, a)
            print("  ", a["service"], a["date"], "->", status)
            log.write(json.dumps({"status": status, "payload": a}) + "\n")
    print("Log: docs/alerts_sent.jsonl")