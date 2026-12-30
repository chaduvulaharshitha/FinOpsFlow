import duckdb

con = duckdb.connect("finopsflow.duckdb", read_only=True)

print("1. COST POOLS AND ALLOCATION POLICY (Sep-Nov)")
rows = con.execute("""
    SELECT BusinessUnit, MAX(PctCostedToUsers), SUM(EffectiveCost), SUM(UserFacingCost)
    FROM allocated_cost_daily
    GROUP BY BusinessUnit
    ORDER BY BusinessUnit
""").fetchall()
tot_all = sum(r[2] for r in rows)
tot_user = sum(r[3] for r in rows)
print(f"   {'Business unit':<18}{'% to users':>11}{'Total cost':>15}{'Charged to users':>19}")
for bu, pct, cost, uf in rows:
    print(f"   {bu:<18}{pct:>10}%{cost:>15,.0f}{uf:>19,.0f}")
print(f"   {'TOTAL':<18}{'':>11}{tot_all:>15,.0f}{tot_user:>19,.0f}   ({100 * tot_user / tot_all:.1f}% charged to users)")

print("\n2. COST TO SERVE ONE USER FOR ONE DAY, by plan tier (Sep-Nov average)")
print(f"   {'Tier':<10}{'Users/day':>11}{'Calls/user':>12}{'Cost/user/day':>15}{'x Free':>9}")
tiers = con.execute("""
    SELECT PlanTier,
           AVG(ActiveUsers),
           CAST(SUM(ApiCalls) AS DOUBLE) / SUM(ActiveUsers),
           SUM(AllocatedCost) / SUM(ActiveUsers)
    FROM cost_per_user_by_tier
    GROUP BY PlanTier
    ORDER BY 4
""").fetchall()
free = [t for t in tiers if t[0] == "Free"][0][3]
for tier, users, calls, cpu in tiers:
    print(f"   {tier:<10}{users:>11,.0f}{calls:>12.1f}{cpu:>15.2f}{cpu / free:>8.1f}x")

print("\n3. COST PER PREMIUM USER, week of 12 Oct")
print(f"   {'Date':<12}{'Day':<5}{'Premium users':>14}{'Allocated cost':>16}{'Cost/user':>11}")
for d, u, a, cpu in con.execute("""
    SELECT ChargeDate, ActiveUsers, AllocatedCost, CostPerUser
    FROM cost_per_user_by_tier
    WHERE PlanTier = 'Premium'
      AND ChargeDate BETWEEN DATE '2026-10-12' AND DATE '2026-10-18'
    ORDER BY ChargeDate
""").fetchall():
    print(f"   {str(d):<12}{d.strftime('%a'):<5}{u:>14,}{a:>16,.0f}{cpu:>11.2f}")

alloc, pool = con.execute("""
    SELECT (SELECT SUM(AllocatedCost) FROM cost_per_user_by_tier),
           (SELECT SUM(UserFacingCost) FROM allocated_cost_daily)
""").fetchone()
print(f"\n4. CHECK: allocated {alloc:,.2f} vs pool {pool:,.2f} -> {'PASS' if abs(alloc - pool) < 0.1 else 'FAIL'}")

con.close()