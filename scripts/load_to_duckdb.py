import duckdb
import time

con = duckdb.connect("finopsflow.duckdb")

con.execute("DROP TABLE IF EXISTS t")

con.execute("""
CREATE OR REPLACE TABLE raw_aws_cur AS
SELECT * FROM read_parquet('data/raw/aws_cur.parquet')
""")
con.execute("""
CREATE OR REPLACE TABLE raw_azure_billing AS
SELECT * FROM read_parquet('data/raw/azure_billing.parquet')
""")

for table in ["raw_aws_cur", "raw_azure_billing"]:
    n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(table, "rows:", n)

query = """
SELECT month, ROUND(SUM(cost), 2) AS total_cost FROM (
    SELECT strftime(line_item_usage_start_date, '%Y-%m') AS month,
           line_item_unblended_cost AS cost
    FROM raw_aws_cur
    UNION ALL
    SELECT strftime("Date", '%Y-%m') AS month,
           CostInBillingCurrency AS cost
    FROM raw_azure_billing
)
GROUP BY month
ORDER BY month
"""

print("\nMonthly cost over 10 million rows:")
for run in [1, 2, 3]:
    t0 = time.time()
    rows = con.execute(query).fetchall()
    print("Run", run, "took", round(time.time() - t0, 3), "seconds")
for r in rows:
    print("  ", r)

print("\nTop 3 AmazonEC2 cost days (spike check):")
spike_query = """
SELECT CAST(line_item_usage_start_date AS DATE) AS usage_day,
       ROUND(SUM(line_item_unblended_cost), 0) AS cost
FROM raw_aws_cur
WHERE line_item_product_code = 'AmazonEC2'
GROUP BY usage_day
ORDER BY cost DESC
LIMIT 3
"""
for r in con.execute(spike_query).fetchall():
    print("  ", r)

con.close()