import duckdb

con = duckdb.connect("finopsflow.duckdb", read_only=True)

rows = con.execute("""
WITH cost AS (
    SELECT ChargeDate, SUM(EffectiveCost) AS cost
    FROM daily_cost_by_service
    GROUP BY ChargeDate
),
users AS (
    SELECT ActivityDate, SUM(ActiveUsers) AS users
    FROM raw_daily_active_users
    GROUP BY ActivityDate
)
SELECT c.ChargeDate, c.cost, u.users, c.cost / u.users AS cost_per_user
FROM cost c
JOIN users u ON c.ChargeDate = u.ActivityDate
ORDER BY c.ChargeDate
""").fetchall()

print("Days joined:", len(rows), "(expected 91)")

print("\nCost per active user, week of 12 Oct:")
print(f"   {'Date':<12}{'Day':<5}{'Cost':>12}{'Users':>10}{'Cost/user':>11}")
for d, c, u, cpu in rows:
    if "2026-10-12" <= str(d) <= "2026-10-18":
        print(f"   {str(d):<12}{d.strftime('%a'):<5}{c:>12,.0f}{int(u):>10,}{cpu:>11.2f}")

median = sorted(r[3] for r in rows)[len(rows) // 2]
worst = max(rows, key=lambda r: r[3])
print(f"\nMedian cost per user: ${median:.2f}")
print(f"Highest: {worst[0]} at ${worst[3]:.2f} ({worst[3] / median:.1f}x the median)")

con.close()