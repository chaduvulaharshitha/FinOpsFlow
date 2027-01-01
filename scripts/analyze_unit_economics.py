
import duckdb
import os
from datetime import datetime

# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

DB_PATH = "finopsflow.duckdb"
OUTPUT_DIR = "docs"

os.makedirs(OUTPUT_DIR, exist_ok=True)

con = duckdb.connect(DB_PATH, read_only=True)

report = []

def add_line(message=""):
    print(message)
    report.append(str(message))


add_line("=" * 75)
add_line("FINOPSFLOW - DAY 18 UNIT ECONOMICS ANALYSIS")
add_line("=" * 75)

# --------------------------------------------------
# 2. CHECK DATA AVAILABILITY
# --------------------------------------------------

add_line("\n1. DATA AVAILABILITY")

tables = [
    "allocated_cost_daily",
    "cost_per_user_by_tier"
]

for table in tables:
    count = con.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]

    add_line(f"{table}: {count:,} rows")

# --------------------------------------------------
# 3. CHECK PLAN TIER DATA
# --------------------------------------------------

add_line("\n2. PLAN TIER VALIDATION")

tier_counts = con.execute("""
    SELECT
        PlanTier,
        COUNT(*) AS total_records,
        COUNT(DISTINCT ChargeDate) AS active_days,
        SUM(ActiveUsers) AS total_users,
        SUM(ApiCalls) AS total_api_calls
    FROM cost_per_user_by_tier
    GROUP BY PlanTier
    ORDER BY PlanTier
""").fetchall()

for tier, records, days, users, calls in tier_counts:
    add_line(
        f"{tier:<12} Records: {records:>4} | "
        f"Days: {days:>3} | "
        f"Users: {users:>12,} | "
        f"API Calls: {calls:>15,}"
    )

# --------------------------------------------------
# 4. COST PER USER ANALYSIS
# --------------------------------------------------

add_line("\n3. AVERAGE COST PER USER BY PLAN TIER")

tier_analysis = con.execute("""
    SELECT
        PlanTier,
        AVG(ActiveUsers) AS AvgUsers,
        CAST(SUM(ApiCalls) AS DOUBLE)
            / SUM(ActiveUsers) AS CallsPerUser,
        SUM(AllocatedCost)
            / SUM(ActiveUsers) AS CostPerUser,
        SUM(AllocatedCost) AS TotalAllocatedCost,
        SUM(ApiCalls) AS TotalApiCalls
    FROM cost_per_user_by_tier
    GROUP BY PlanTier
    ORDER BY CostPerUser
""").fetchall()

free_cost = next(
    row[3] for row in tier_analysis
    if row[0] == "Free"
)

add_line(
    f"{'Tier':<12}{'Avg Users':>13}"
    f"{'Calls/User':>13}{'Cost/User':>13}{'Vs Free':>12}"
)

for tier, users, calls, cpu, allocated, api_calls in tier_analysis:

    ratio = cpu / free_cost

    add_line(
        f"{tier:<12}{users:>13,.0f}"
        f"{calls:>13.1f}{cpu:>13.2f}"
        f"{ratio:>11.1f}x"
    )

# --------------------------------------------------
# 5. PREMIUM USER COST ANALYSIS
# --------------------------------------------------

add_line("\n4. PREMIUM USER ANALYSIS - OCTOBER 12 TO 18")

premium_rows = con.execute("""
    SELECT
        ChargeDate,
        ActiveUsers,
        ApiCalls,
        AllocatedCost,
        CostPerUser,
        CostPer1kApiCalls
    FROM cost_per_user_by_tier
    WHERE PlanTier = 'Premium'
      AND ChargeDate BETWEEN
          DATE '2026-10-12' AND DATE '2026-10-18'
    ORDER BY ChargeDate
""").fetchall()

add_line(
    f"{'Date':<13}{'Users':>10}"
    f"{'API Calls':>13}{'Allocated':>16}"
    f"{'Cost/User':>13}"
)

for day, users, calls, allocated, cpu, cost_1k in premium_rows:
    add_line(
        f"{str(day):<13}{users:>10,}"
        f"{calls:>13,}{allocated:>16,.2f}"
        f"{cpu:>13.2f}"
    )

# --------------------------------------------------
# 6. DETECT COST SPIKE
# --------------------------------------------------

add_line("\n5. COST SPIKE ANALYSIS")

spike_result = con.execute("""
    WITH premium_cost AS (
        SELECT
            ChargeDate,
            CostPerUser
        FROM cost_per_user_by_tier
        WHERE PlanTier = 'Premium'
    ),

    baseline AS (
        SELECT AVG(CostPerUser) AS avg_cost
        FROM premium_cost
        WHERE ChargeDate BETWEEN
            DATE '2026-10-09' AND DATE '2026-10-15'
    )

    SELECT
        p.ChargeDate,
        p.CostPerUser,
        b.avg_cost,
        (
            (p.CostPerUser - b.avg_cost)
            / NULLIF(b.avg_cost, 0)
        ) * 100 AS percentage_increase
    FROM premium_cost p
    CROSS JOIN baseline b
    WHERE p.ChargeDate = DATE '2026-10-16'
""").fetchone()

if spike_result:
    day, actual, baseline, increase = spike_result

    add_line(f"Spike date: {day}")
    add_line(f"Premium cost per user: ${actual:.2f}")
    add_line(f"Previous 7-day baseline: ${baseline:.2f}")
    add_line(f"Increase: {increase:+.2f}%")

# --------------------------------------------------
# 7. DATA QUALITY CHECKS
# --------------------------------------------------

add_line("\n6. DATA QUALITY CHECKS")

checks = {}

checks["Expected 273 tier records"] = (
    con.execute("""
        SELECT COUNT(*) FROM cost_per_user_by_tier
    """).fetchone()[0] == 273
)

checks["Expected 91 distinct days"] = (
    con.execute("""
        SELECT COUNT(DISTINCT ChargeDate)
        FROM cost_per_user_by_tier
    """).fetchone()[0] == 91
)

checks["Exactly three tiers per day"] = (
    con.execute("""
        SELECT COUNT(*) FROM (
            SELECT ChargeDate
            FROM cost_per_user_by_tier
            GROUP BY ChargeDate
            HAVING COUNT(DISTINCT PlanTier) != 3
        )
    """).fetchone()[0] == 0
)

checks["No null cost-per-user values"] = (
    con.execute("""
        SELECT COUNT(*)
        FROM cost_per_user_by_tier
        WHERE CostPerUser IS NULL
    """).fetchone()[0] == 0
)

checks["No negative allocated costs"] = (
    con.execute("""
        SELECT COUNT(*)
        FROM cost_per_user_by_tier
        WHERE AllocatedCost < 0
    """).fetchone()[0] == 0
)

checks["Positive active users"] = (
    con.execute("""
        SELECT COUNT(*)
        FROM cost_per_user_by_tier
        WHERE ActiveUsers <= 0
    """).fetchone()[0] == 0
)

for name, passed in checks.items():
    add_line(
        f"{name}: {'PASS' if passed else 'FAIL'}"
    )

# --------------------------------------------------
# 8. COST ALLOCATION RECONCILIATION
# --------------------------------------------------

add_line("\n7. ALLOCATION RECONCILIATION")

allocated, pool = con.execute("""
    SELECT
        (SELECT SUM(AllocatedCost)
         FROM cost_per_user_by_tier),

        (SELECT SUM(UserFacingCost)
         FROM allocated_cost_daily)
""").fetchone()

difference = abs(allocated - pool)

add_line(f"Allocated total: ${allocated:,.2f}")
add_line(f"User-facing pool: ${pool:,.2f}")
add_line(f"Difference: ${difference:,.6f}")

allocation_pass = difference < 0.1

add_line(
    f"Reconciliation: {'PASS' if allocation_pass else 'FAIL'}"
)

# --------------------------------------------------
# 9. FINAL STATUS
# --------------------------------------------------

all_passed = all(checks.values()) and allocation_pass

add_line("\n" + "=" * 75)

if all_passed:
    add_line("DAY 18 VALIDATION: SUCCESS")
else:
    add_line("DAY 18 VALIDATION: REVIEW REQUIRED")

add_line("=" * 75)

# --------------------------------------------------
# 10. SAVE REPORT
# --------------------------------------------------

report_path = os.path.join(
    OUTPUT_DIR,
    "day18_unit_economics_report.txt"
)

with open(report_path, "w", encoding="utf-8") as file:
    file.write("\n".join(report))

add_line(f"\nReport saved: {report_path}")

con.close()
