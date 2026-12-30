{{ config(materialized='table') }}

select
    c.ChargeDate,
    c.BusinessUnit,
    p.PctCostedToUsers,
    sum(c.EffectiveCost) as EffectiveCost,
    sum(c.EffectiveCost) * p.PctCostedToUsers / 100.0 as UserFacingCost
from {{ ref('daily_cost_by_business_unit') }} c
join {{ ref('allocation_policy') }} p
    on c.BusinessUnit = p.BusinessUnit
group by c.ChargeDate, c.BusinessUnit, p.PctCostedToUsers