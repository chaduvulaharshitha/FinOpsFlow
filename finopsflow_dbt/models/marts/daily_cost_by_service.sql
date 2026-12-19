{{ config(materialized='table') }}

select
    cast(ChargePeriodStart as date) as ChargeDate,
    ProviderName,
    ServiceCategory,
    ServiceName,
    sum(BilledCost) as BilledCost,
    sum(EffectiveCost) as EffectiveCost,
    sum(ConsumedQuantity) as ConsumedQuantity,
    count(*) as ChargeLines
from {{ ref('focus_billing') }}
group by 1, 2, 3, 4