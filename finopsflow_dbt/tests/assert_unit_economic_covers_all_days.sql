select *
from (
    select
        (select count(*) from {{ ref('unit_economics_daily') }}) as unit_days,
        (select count(distinct ChargeDate) from {{ ref('daily_cost_by_account') }}) as cost_days
)
where unit_days <> cost_days