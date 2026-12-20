import os
import duckdb

con = duckdb.connect("finopsflow.duckdb", read_only=True)
lines = []


def out(text=""):
    print(text)
    lines.append(str(text))


def show_row(title, sql, params=None):
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    row = dict(zip(cols, cur.fetchone()))
    out(title)
    for c, v in row.items():
        out(f"   {c:<28} {v}")
    out()
    return row


out("=" * 70)
out("FINOPSFLOW NORMALIZATION AUDIT")
out("=" * 70)

# 1. Same schema proof
out("\n1. SAME SCHEMA PROOF: one AWS EC2 row and one Azure VM row\n")

aws = show_row(
    "AWS EC2 - RAW (CUR format)",
    "SELECT * FROM raw_aws_cur WHERE line_item_product_code = 'AmazonEC2' LIMIT 1",
)
show_row(
    "AWS EC2 - AFTER (FOCUS format)",
    """SELECT * FROM focus_billing
       WHERE ProviderName = 'AWS' AND ResourceId = ?
         AND ChargePeriodStart = ? AND BilledCost = ? LIMIT 1""",
    [aws["line_item_resource_id"], aws["line_item_usage_start_date"],
     aws["line_item_unblended_cost"]],
)

az = show_row(
    "Azure VM - RAW (Azure format)",
    "SELECT * FROM raw_azure_billing WHERE MeterCategory = 'Virtual Machines' LIMIT 1",
)
show_row(
    "Azure VM - AFTER (FOCUS format)",
    """SELECT * FROM focus_billing
       WHERE ProviderName = 'Azure' AND ResourceId = ?
         AND ChargePeriodStart = CAST(? AS TIMESTAMP) AND BilledCost = ? LIMIT 1""",
    [az["ResourceId"], az["Date"], az["CostInBillingCurrency"]],
)

# 2. Reconciliation
out("2. RECONCILIATION: raw totals vs FOCUS totals")
raw_aws = con.execute(
    "SELECT COUNT(*), SUM(line_item_unblended_cost), SUM(savings_plan_effective_cost) FROM raw_aws_cur"
).fetchone()
raw_az = con.execute(
    "SELECT COUNT(*), SUM(CostInBillingCurrency), SUM(ROUND(Quantity * EffectivePrice, 6)) FROM raw_azure_billing"
).fetchone()
focus = {
    p: (n, b, e)
    for p, n, b, e in con.execute(
        "SELECT ProviderName, COUNT(*), SUM(BilledCost), SUM(EffectiveCost) "
        "FROM focus_billing GROUP BY ProviderName"
    ).fetchall()
}

ok = True
for name, raw in [("AWS", raw_aws), ("Azure", raw_az)]:
    f = focus[name]
    match = raw[0] == f[0] and abs(raw[1] - f[1]) < 0.1 and abs(raw[2] - f[2]) < 0.1
    ok = ok and match
    out(f"   {name}: rows raw={raw[0]:,} focus={f[0]:,}")
    out(f"        BilledCost    raw={raw[1]:,.2f} focus={f[1]:,.2f}")
    out(f"        EffectiveCost raw={raw[2]:,.2f} focus={f[2]:,.2f}")
    out(f"        Result: {'PASS' if match else 'FAIL'}")

# 3. Service mapping
out("\n3. SERVICE MAPPING (provider service -> FOCUS ServiceCategory)")
for p, s, c in con.execute(
    "SELECT DISTINCT ProviderName, ServiceName, ServiceCategory "
    "FROM focus_billing ORDER BY ServiceCategory, ProviderName"
).fetchall():
    out(f"   {p:<6} {s:<28} -> {c}")

# 4. Cross-cloud comparison
out("\n4. CROSS-CLOUD COMPARISON: EffectiveCost by ServiceCategory (Sep-Nov)")
out(f"   {'Category':<12} {'AWS':>16} {'Azure':>16}")
for cat, a, z in con.execute(
    """SELECT ServiceCategory,
              SUM(CASE WHEN ProviderName = 'AWS' THEN EffectiveCost END),
              SUM(CASE WHEN ProviderName = 'Azure' THEN EffectiveCost END)
       FROM monthly_cost_summary GROUP BY ServiceCategory ORDER BY ServiceCategory"""
).fetchall():
    out(f"   {cat:<12} {a:>16,.2f} {z:>16,.2f}")

# 5. Summary tables
out("\n5. DBT SUMMARY TABLES")
for t in ["daily_cost_by_account", "daily_cost_by_service", "monthly_cost_summary"]:
    n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    out(f"   {t:<26} {n:,} rows")

out("\nOVERALL RESULT: " + ("PASS" if ok else "FAIL"))

os.makedirs("docs", exist_ok=True)
with open("docs/audit_report.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

con.close()