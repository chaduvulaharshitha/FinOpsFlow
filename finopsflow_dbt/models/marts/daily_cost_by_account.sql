{{ config(materialized='table') }}

select
    cast(ChargePeriodStart as date) as ChargeDate,
    ProviderName,
    BillingAccountId,
    sum(BilledCost) as BilledCost,
    sum(EffectiveCost) as EffectiveCost,
    count(*) as ChargeLines
from {{ ref('focus_billing') }}
group by 1, 2, 3