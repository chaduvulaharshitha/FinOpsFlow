{{ config(materialized='table') }}

with cost as (
    select
        ChargeDate,
        sum(BilledCost) as BilledCost,
        sum(EffectiveCost) as EffectiveCost
    from {{ ref('daily_cost_by_account') }}
    group by 1
),

users as (
    select
        ActivityDate,
        sum(ActiveUsers) as ActiveUsers,
        sum(case when PlanTier = 'Premium' then ActiveUsers else 0 end) as PremiumUsers,
        sum(ApiCalls) as ApiCalls
    from {{ ref('stg_daily_active_users') }}
    group by 1
),

joined as (
    select
        c.ChargeDate,
        c.BilledCost,
        c.EffectiveCost,
        u.ActiveUsers,
        u.PremiumUsers,
        u.ApiCalls,
        c.EffectiveCost / u.ActiveUsers as CostPerUser,
        1000.0 * c.EffectiveCost / u.ApiCalls as CostPer1kApiCalls
    from cost c
    join users u
        on c.ChargeDate = u.ActivityDate
),

with_baseline as (
    select
        *,
        avg(CostPerUser) over (
            order by ChargeDate
            rows between 7 preceding and 1 preceding
        ) as Prev7DayAvgCostPerUser
    from joined
)

select
    *,
    round(100 * (CostPerUser / Prev7DayAvgCostPerUser - 1), 1) as PctVsPrev7Days
from with_baseline