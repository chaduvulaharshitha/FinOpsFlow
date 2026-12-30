select *
from (
    select
        (select sum(AllocatedCost) from {{ ref('cost_per_user_by_tier') }}) as allocated_total,
        (select sum(UserFacingCost) from {{ ref('allocated_cost_daily') }}) as pool_total
)
where abs(allocated_total - pool_total) > 0.1