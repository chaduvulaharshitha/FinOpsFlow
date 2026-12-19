{{ config(materialized='table') }}

with monthly as (
    select
        strftime(ChargeDate, '%Y-%m') as ChargeMonth,
        ProviderName,
        ServiceCategory,
        sum(BilledCost) as BilledCost,
        sum(EffectiveCost) as EffectiveCost,
        sum(ChargeLines) as ChargeLines
    from {{ ref('daily_cost_by_service') }}
    group by 1, 2, 3
)

select
    *,
    round(100 * EffectiveCost / sum(EffectiveCost) over (partition by ChargeMonth), 2) as PctOfMonth
from monthly