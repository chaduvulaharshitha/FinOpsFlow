import duckdb
import time

con = duckdb.connect("finopsflow.duckdb", read_only=True)

print("Columns in focus_billing:")
for row in con.execute("DESCRIBE focus_billing").fetchall():
    print("  ", row[0], "-", row[1])

print("\nTotal rows:", con.execute("SELECT COUNT(*) FROM focus_billing").fetchone()[0])

print("\nOne AWS EC2 row and one Azure VM row, same schema:")
sample = """
(SELECT * FROM focus_billing WHERE ProviderName = 'AWS' AND ServiceName = 'AmazonEC2' LIMIT 1)
UNION ALL
(SELECT * FROM focus_billing WHERE ProviderName = 'Azure' AND ServiceName = 'Virtual Machines' LIMIT 1)
"""
for r in con.execute(sample).fetchall():
    print("  ", r)

query = """
SELECT strftime(ChargePeriodStart, '%Y-%m') AS month,
       ProviderName,
       ROUND(SUM(EffectiveCost), 2) AS effective_cost
FROM focus_billing
GROUP BY month, ProviderName
ORDER BY month, ProviderName
"""
print("\nEffectiveCost by month and cloud:")
for run in [1, 2, 3]:
    t0 = time.time()
    rows = con.execute(query).fetchall()
    print("Run", run, "took", round(time.time() - t0, 3), "seconds")
for r in rows:
    print("  ", r)

con.close()