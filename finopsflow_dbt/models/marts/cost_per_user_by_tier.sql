{{ config(materialized='table') }}

with pool as (
    select
        ChargeDate,
        sum(UserFacingCost) as UserFacingCost,
        sum(EffectiveCost) as TotalCost
    from {{ ref('allocated_cost_daily') }}
    group by 1
),

tiers as (
    select
        ActivityDate,
        PlanTier,
        ActiveUsers,
        ApiCalls,
        cast(ApiCalls as double) / sum(ApiCalls) over (partition by ActivityDate) as CallShare
    from {{ ref('stg_daily_active_users') }}
)

select
    t.ActivityDate as ChargeDate,
    t.PlanTier,
    t.ActiveUsers,
    t.ApiCalls,
    t.CallShare,
    p.UserFacingCost * t.CallShare as AllocatedCost,
    p.UserFacingCost * t.CallShare / t.ActiveUsers as CostPerUser,
    p.UserFacingCost * t.CallShare * 1000.0 / t.ApiCalls as CostPer1kApiCalls
from tiers t
join pool p
    on t.ActivityDate = p.ChargeDate