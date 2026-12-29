select *
from (
    select
        (select sum(EffectiveCost) from {{ ref('focus_billing') }}) as focus_total,
        (select sum(EffectiveCost) from {{ ref('daily_cost_by_business_unit') }}) as business_unit_total,
        (select sum(EffectiveCost) from {{ ref('unit_economics_daily') }}) as unit_total
)
where abs(focus_total - business_unit_total) > 0.1
   or abs(focus_total - unit_total) > 0.1