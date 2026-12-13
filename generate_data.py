import duckdb
import os
import time

ROWS_PER_CLOUD = 5_000_000
OUT_DIR = "data/raw"

os.makedirs(OUT_DIR, exist_ok=True)
con = duckdb.connect()
t0 = time.time()

# ---------------- AWS (CUR style) ----------------
con.execute(f"""
COPY (
    WITH base AS MATERIALIZED (
        SELECT
            floor(random() * 5)::INT   AS acct_ix,
            floor(random() * 5)::INT   AS svc_ix,
            floor(random() * 4)::INT   AS reg_ix,
            floor(random() * 3)::INT   AS lt_ix,
            floor(random() * 91)::INT  AS day_ix,
            floor(random() * 24)::INT  AS hr,
            floor(random() * 2000)::INT AS res_ix,
            1 + random() * 99          AS usage_amt
        FROM range({ROWS_PER_CLOUD})
    ),
    calc AS (
        SELECT *,
            [0.096, 0.023, 0.17, 0.0000166, 0.085][svc_ix + 1] AS price,
            CASE WHEN svc_ix = 0 AND day_ix = 45 THEN 8 ELSE 1 END AS spike,
            CASE WHEN lt_ix = 1 THEN 0.72 ELSE 1.0 END AS disc
        FROM base
    )
    SELECT
        ['111111111111','222222222222','333333333333','444444444444','555555555555'][acct_ix + 1] AS line_item_usage_account_id,
        TIMESTAMP '2026-09-01' + to_days(day_ix) + to_hours(hr) AS line_item_usage_start_date,
        ['AmazonEC2','AmazonS3','AmazonRDS','AWSLambda','AmazonCloudFront'][svc_ix + 1] AS line_item_product_code,
        'res-' || lpad(res_ix::VARCHAR, 5, '0') AS line_item_resource_id,
        ['us-east-1','eu-west-1','ap-south-1','ap-southeast-1'][reg_ix + 1] AS product_region,
        ['Usage','SavingsPlanCoveredUsage','DiscountedUsage'][lt_ix + 1] AS line_item_line_item_type,
        round(usage_amt, 4) AS line_item_usage_amount,
        round(usage_amt * price * spike, 6) AS line_item_unblended_cost,
        round(usage_amt * price * spike * disc, 6) AS savings_plan_effective_cost
    FROM calc
) TO '{OUT_DIR}/aws_cur.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
print("AWS file done:", round(time.time() - t0, 1), "seconds")

# ---------------- Azure style ----------------
con.execute(f"""
COPY (
    WITH base AS MATERIALIZED (
        SELECT
            floor(random() * 4)::INT   AS sub_ix,
            floor(random() * 5)::INT   AS svc_ix,
            floor(random() * 4)::INT   AS loc_ix,
            floor(random() * 3)::INT   AS ct_ix,
            floor(random() * 91)::INT  AS day_ix,
            floor(random() * 2000)::INT AS res_ix,
            1 + random() * 99          AS qty
        FROM range({ROWS_PER_CLOUD})
    ),
    calc AS (
        SELECT *,
            [0.10, 0.02, 0.18, 0.00002, 0.08][svc_ix + 1] AS price,
            CASE WHEN ct_ix = 2 THEN 0.9 ELSE 1.0 END AS eff
        FROM base
    )
    SELECT
        DATE '2026-09-01' + day_ix AS Date,
        ['sub-aaaa-1111','sub-bbbb-2222','sub-cccc-3333','sub-dddd-4444'][sub_ix + 1] AS SubscriptionId,
        ['Virtual Machines','Storage','SQL Database','Functions','Content Delivery Network'][svc_ix + 1] AS MeterCategory,
        'vm-' || lpad(res_ix::VARCHAR, 5, '0') AS ResourceId,
        ['eastus','westeurope','centralindia','southeastasia'][loc_ix + 1] AS ResourceLocation,
        ['Usage','Usage','Purchase'][ct_ix + 1] AS ChargeType,
        round(qty, 4) AS Quantity,
        round(qty * price, 6) AS CostInBillingCurrency,
        round(price * eff, 8) AS EffectivePrice
    FROM calc
) TO '{OUT_DIR}/azure_billing.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
print("Azure file done:", round(time.time() - t0, 1), "seconds")

# ---------------- Check ----------------
for name in ["aws_cur", "azure_billing"]:
    path = f"{OUT_DIR}/{name}.parquet"
    n = con.execute(f"SELECT COUNT(*) FROM read_parquet('{path}')").fetchone()[0]
    mb = round(os.path.getsize(path) / 1024 / 1024, 1)
    print(name, "rows:", n, "| size MB:", mb)
    for row in con.execute(f"SELECT * FROM read_parquet('{path}') LIMIT 3").fetchall():
        print("  ", row)