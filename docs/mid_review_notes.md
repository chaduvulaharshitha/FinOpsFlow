# FinOpsFlow Mid-Review Notes

## A. Slide Content (8 slides)

### Slide 1: Title
- FinOpsFlow: Cloud Cost Intelligence and Unit Economics Engine
- Mid-project review | Infotact Solutions internship | Harshitha

### Slide 2: The Problem
- Companies spend millions on AWS and Azure.
- Each cloud bills in a different format, with millions of rows.
- Dashboards show "EC2 spend", but the CFO asks "what did one premium user cost last Tuesday?"

### Slide 3: Solution and Architecture
- Picture: dbt lineage graph (screenshot) or docs/architecture.md diagram.
- Python generator -> Parquet -> DuckDB -> dbt (FOCUS) -> summary tables -> dashboard.

### Slide 4: The Data
- No dataset was given, so I generated 10 million synthetic rows: 5M AWS CUR style, 5M Azure style.
- Same charge, different names: AWS line_item_unblended_cost = Azure CostInBillingCurrency.
- A cost spike is planted (EC2 on 2026-10-16) for anomaly detection later.

### Slide 5: FOCUS Normalization
- Both clouds mapped to the same 12 FOCUS columns.
- Service mapping: AmazonEC2 and Azure Virtual Machines both become Compute.
- Picture: audit report section 1 (same charge before and after, AWS row and Azure row side by side).

### Slide 6: Quality and Performance
- 21 dbt tests pass: not null, accepted values, no negative costs, date range, raw-to-FOCUS reconciliation.
- Audit: row counts and totals match the raw data for both clouds.
- Mentor target: monthly cost over 10 million rows in under 1 second. Result: Q1 best time = 
0.141s (copy from docs/benchmark_report.txt).

### Slide 7: Dashboard Demo
- Picture: dashboard screenshot.
- Filters, KPI cards, automatic insight, spike on 16 Oct driven by AmazonEC2.

### Slide 8: Progress and Next Steps
- Done (about 50%): data generation, DuckDB, FOCUS normalization, dbt models and tests, audit, benchmark, documentation, dashboard v2.
- Week 3: daily active users data, cost per user (unit economics), waterfall chart.
- Week 4: Isolation Forest anomaly detection, webhook alert, Sankey chart, final report.
- Note: Streamlit and Plotly used instead of Superset (easier on Windows).

## B. Demo Script (about 7 minutes)

Before starting: terminal open at the project root with (venv) active, dashboard not running, Mid Review Proofs folder open as backup.

1. (1 min) Say the problem in one sentence. Open the GitHub repo and show the README and the commit history.
2. (1 min) Show docs/architecture.md on GitHub, or the dbt lineage screenshot. Explain the layers: raw, staging, FOCUS, summary.
3. (1 min) Run `python scripts\audit_normalization.py`. Scroll to section 1: the same charge before and after, AWS and Azure in one schema. Point at section 2: PASS.
4. (1 min) Run `python scripts\benchmark_queries.py`. Point at the Q1 line: under 1 second over 10 million rows.
5. (1 min) Run `cd finopsflow_dbt`, then `dbt test`, then `cd ..`. Say "21 data tests". If it is slow, show the screenshot instead.
6. (2 min) Run `streamlit run dashboard\app.py`. Show the KPI cards, the insight box, filters, the spike on 16 Oct in the Services tab, and the Monthly tab.
7. (30 sec) Close with next steps: unit economics, anomaly detection, Sankey.

Backup plan: if anything fails live, use the screenshots in Mid Review Proofs.

## C. Likely Questions and Answers

1. Why synthetic data? The mentor gave no dataset, and real billing data is confidential. My generator copies the real AWS CUR and Azure column styles.
2. What is FOCUS? The FinOps Foundation's open standard for cloud billing columns, so AWS, Azure and GCP bills can be compared in one schema.
3. BilledCost vs EffectiveCost? Billed is what the invoice says. Effective includes discounts such as savings plans and reservations.
4. How do you know the conversion lost nothing? Two dbt tests and the audit compare row counts and total costs between raw and FOCUS tables. They match.
5. Why DuckDB? It is a fast analytical (OLAP) database that runs as one file with no server. It handles 10 million rows in about a tenth of a second.
6. Why Streamlit instead of Superset? Superset is hard to install on Windows. Streamlit with Plotly draws the same charts, and I can add Sankey and waterfall charts in code.
7. How will unit economics work? I will generate a daily active users dataset, join it with cost per day, and allocate shared compute and database cost across users to get cost per user.
8. How will anomaly detection work? An Isolation Forest model on daily cost per service. The planted spike on 2026-10-16 is the test case. A webhook alert fires when a spike is found.
9. What is dbt? A tool where you write SQL select files and it builds tables, runs tests and documents the lineage.
10. What was hardest? Windows setup issues and file paths. Fixed by using a virtual environment, .gitignore for big files, and clear folder structure.