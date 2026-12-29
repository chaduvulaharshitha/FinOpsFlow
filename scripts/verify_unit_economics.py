import duckdb

con = duckdb.connect("finopsflow.duckdb", read_only=True)

print("1. COST BY BUSINESS UNIT (Sep-Nov, EffectiveCost)")
rows = con.execute("""
    SELECT BusinessUnit, Environment, SUM(EffectiveCost) AS cost
    FROM daily_cost_by_business_unit
    GROUP BY 1, 2
    ORDER BY BusinessUnit, Environment
""").fetchall()
total = sum(r[2] for r in rows)
for bu, env, cost in rows:
    print(f"   {bu:<16}{env:<16}{cost:>14,.0f}  {100 * cost / total:5.1f}%")
print(f"   {'TOTAL':<32}{total:>14,.0f}")

print("\n2. UNIT ECONOMICS, week of 12 Oct")
print(f"   {'Date':<12}{'Day':<5}{'Cost':>10}{'Users':>9}{'$/user':>8}{'$/1k calls':>12}{'vs prev 7d':>12}")
for d, c, u, cpu, k, pct in con.execute("""
    SELECT ChargeDate, EffectiveCost, ActiveUsers, CostPerUser,
           CostPer1kApiCalls, PctVsPrev7Days
    FROM unit_economics_daily
    WHERE ChargeDate BETWEEN DATE '2026-10-12' AND DATE '2026-10-18'
    ORDER BY ChargeDate
""").fetchall():
    print(f"   {str(d):<12}{d.strftime('%a'):<5}{c:>10,.0f}{int(u):>9,}{cpu:>8.2f}{k:>12.2f}{pct:>11.1f}%")

print("\n3. BIGGEST COST-PER-USER JUMPS vs PREVIOUS 7 DAYS")
for d, cpu, pct in con.execute("""
    SELECT ChargeDate, CostPerUser, PctVsPrev7Days
    FROM unit_economics_daily
    WHERE PctVsPrev7Days IS NOT NULL
    ORDER BY PctVsPrev7Days DESC
    LIMIT 5
""").fetchall():
    print(f"   {d}  {d.strftime('%a')}  ${cpu:.2f}  {pct:+.1f}%")

print("\n4. ROW COUNTS")
for t in ["daily_cost_by_business_unit", "unit_economics_daily"]:
    n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"   {t:<30}{n:,} rows")

con.close()