select distinct c.BusinessUnit
from {{ ref('daily_cost_by_business_unit') }} c
left join {{ ref('allocation_policy') }} p
    on c.BusinessUnit = p.BusinessUnit
where p.BusinessUnit is null