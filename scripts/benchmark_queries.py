import os
import statistics
import sys
import time

import duckdb

RUNS = 5

con = duckdb.connect("finopsflow.duckdb", read_only=True)
lines = []


def out(text=""):
    print(text)
    lines.append(str(text))


QUERIES = {
    "Q1 Monthly EffectiveCost, all rows": """
        SELECT strftime(ChargePeriodStart, '%Y-%m') AS month,
               SUM(EffectiveCost) AS cost
        FROM focus_billing GROUP BY month ORDER BY month""",
    "Q2 Cost by cloud and service category": """
        SELECT ProviderName, ServiceCategory,
               SUM(BilledCost), SUM(EffectiveCost)
        FROM focus_billing GROUP BY 1, 2""",
    "Q3 Daily cost by account": """
        SELECT CAST(ChargePeriodStart AS DATE) AS day, BillingAccountId,
               SUM(EffectiveCost)
        FROM focus_billing GROUP BY 1, 2""",
    "Q4 Filtered: EC2 in October": """
        SELECT COUNT(*), SUM(EffectiveCost)
        FROM focus_billing
        WHERE ServiceName = 'AmazonEC2'
          AND ChargePeriodStart >= TIMESTAMP '2026-10-01'
          AND ChargePeriodStart < TIMESTAMP '2026-11-01'""",
    "Q5 Top 10 resources by cost": """
        SELECT ResourceId, SUM(EffectiveCost) AS cost
        FROM focus_billing GROUP BY ResourceId
        ORDER BY cost DESC LIMIT 10""",
    "Q6 Dashboard read from summary table": """
        SELECT * FROM monthly_cost_summary""",
}

total_rows = con.execute("SELECT COUNT(*) FROM focus_billing").fetchone()[0]

out("=" * 70)
out("FINOPSFLOW QUERY BENCHMARK")
out("=" * 70)
out(f"DuckDB version : {duckdb.__version__}")
out(f"Python version : {sys.version.split()[0]}")
out(f"Rows in focus_billing : {total_rows:,}")
out(f"Each query run {RUNS} times\n")

best_q1 = None
for name, sql in QUERIES.items():
    times = []
    for _ in range(RUNS):
        t0 = time.perf_counter()
        con.execute(sql).fetchall()
        times.append(time.perf_counter() - t0)
    if name.startswith("Q1"):
        best_q1 = min(times)
    out(f"{name:<40} best {min(times):.3f}s  avg {statistics.mean(times):.3f}s  worst {max(times):.3f}s")

out()
out("Mentor target: monthly cost over 10 million rows in under 1 second")
out(f"Q1 best time: {best_q1:.3f}s -> {'PASS' if best_q1 < 1 and total_rows >= 10_000_000 else 'FAIL'}")

os.makedirs("docs", exist_ok=True)
with open("docs/benchmark_report.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

con.close()