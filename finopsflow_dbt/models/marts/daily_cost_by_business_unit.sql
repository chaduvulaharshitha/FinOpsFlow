{{ config(materialized='table') }}

select
    a.ChargeDate,
    a.ProviderName,
    m.BusinessUnit,
    m.Environment,
    sum(a.BilledCost) as BilledCost,
    sum(a.EffectiveCost) as EffectiveCost
from {{ ref('daily_cost_by_account') }} a
join {{ ref('account_business_unit') }} m
    on a.BillingAccountId = m.BillingAccountId
group by 1, 2, 3, 4