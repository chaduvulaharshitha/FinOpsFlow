import os

import duckdb

OUT_DIR = "data/raw"
PARQUET = f"{OUT_DIR}/daily_active_users.parquet"
START = "2026-09-01"
DAYS = 91

os.makedirs(OUT_DIR, exist_ok=True)

# ---------- 1. Generate the data ----------
con = duckdb.connect()
con.execute("SELECT setseed(0.42)")

con.execute(f"""
COPY (
    WITH days AS (
        SELECT
            i AS day_ix,
            DATE '{START}' + CAST(i AS INTEGER) AS ActivityDate,
            dayofweek(DATE '{START}' + CAST(i AS INTEGER)) AS dow
        FROM range({DAYS}) t(i)
    ),
    tiers AS (
        SELECT * FROM (VALUES
            ('Free',     40000, 20.0),
            ('Standard',  9000, 60.0),
            ('Premium',   2500, 150.0)
        ) v(PlanTier, base_users, calls_per_user)
    ),
    calc AS MATERIALIZED (
        SELECT
            d.ActivityDate,
            t.PlanTier,
            t.base_users
                * pow(1.004, d.day_ix)
                * CASE d.dow WHEN 6 THEN 0.80 WHEN 0 THEN 0.75 ELSE 1.0 END
                * (0.97 + random() * 0.06) AS users_f,
            t.calls_per_user * (0.9 + random() * 0.2) AS calls_f
        FROM days d CROSS JOIN tiers t
    )
    SELECT
        ActivityDate,
        PlanTier,
        round(users_f)::INT AS ActiveUsers,
        round(users_f * calls_f)::BIGINT AS ApiCalls
    FROM calc
    ORDER BY ActivityDate, PlanTier
) TO '{PARQUET}' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
print("Parquet written:", PARQUET)

# ---------- 2. Check the file ----------
n = con.execute(f"SELECT COUNT(*) FROM read_parquet('{PARQUET}')").fetchone()[0]
print("Rows:", n, "(expected", DAYS * 3, ")")

print("\nAverage per day by plan tier:")
for tier, users, calls in con.execute(f"""
    SELECT PlanTier, round(avg(ActiveUsers)), round(avg(ApiCalls))
    FROM read_parquet('{PARQUET}')
    GROUP BY PlanTier ORDER BY avg(ActiveUsers) DESC
""").fetchall():
    print(f"   {tier:<10} users {int(users):>8,}   api calls {int(calls):>12,}")

print("\nTotal active users, week of 12 Oct (weekend dip expected):")
for d, u in con.execute(f"""
    SELECT ActivityDate, SUM(ActiveUsers)
    FROM read_parquet('{PARQUET}')
    WHERE ActivityDate BETWEEN DATE '2026-10-12' AND DATE '2026-10-18'
    GROUP BY ActivityDate ORDER BY ActivityDate
""").fetchall():
    print("  ", d, d.strftime("%a"), f"{u:,}")
con.close()

# ---------- 3. Load into the project database ----------
db = duckdb.connect("finopsflow.duckdb")
db.execute(f"""
CREATE OR REPLACE TABLE raw_daily_active_users AS
SELECT * FROM read_parquet('{PARQUET}')
""")
loaded = db.execute("SELECT COUNT(*) FROM raw_daily_active_users").fetchone()[0]
print("\nLoaded table raw_daily_active_users:", loaded, "rows")
db.close()