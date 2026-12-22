# FinOpsFlow Architecture

```mermaid
flowchart TD
    A["Python generator<br/>scripts/generate_data.py"] --> B["Parquet files<br/>aws_cur, azure_billing"]
    B --> C["DuckDB raw tables<br/>raw_aws_cur, raw_azure_billing"]
    C --> D["dbt staging views<br/>stg_aws_cur, stg_azure_billing"]
    D --> E["focus_billing<br/>10M rows, 12 FOCUS columns"]
    E --> F["daily_cost_by_account<br/>daily_cost_by_service"]
    F --> G["monthly_cost_summary"]
    F --> H["Streamlit dashboard"]
    G --> H
    E --> I["Anomaly detection (Week 4)"]
    E --> J["Unit economics (Week 3)"]
    K["Daily active users data (Week 3)"] --> J
    J --> H
    I --> H
```

## Layers

- **Ingestion:** Python writes mock billing data as Parquet.
- **Storage:** DuckDB holds raw tables and dbt models in one file.
- **Transformation:** dbt maps both clouds to the FOCUS schema and builds summary tables.
- **Serving:** the dashboard reads the small summary tables, so charts load instantly.