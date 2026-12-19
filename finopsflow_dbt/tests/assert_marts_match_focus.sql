select *
from (
    select
        (select sum(EffectiveCost) from {{ ref('focus_billing') }}) as focus_total,
        (select sum(EffectiveCost) from {{ ref('daily_cost_by_account') }}) as account_total,
        (select sum(EffectiveCost) from {{ ref('daily_cost_by_service') }}) as service_total,
        (select sum(EffectiveCost) from {{ ref('monthly_cost_summary') }}) as monthly_total
)
where abs(focus_total - account_total) > 0.1
   or abs(focus_total - service_total) > 0.1
   or abs(focus_total - monthly_total) > 0.1