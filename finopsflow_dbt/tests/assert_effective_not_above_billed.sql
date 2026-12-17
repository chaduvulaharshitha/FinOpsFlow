select *
from {{ ref('focus_billing') }}
where EffectiveCost > BilledCost + 0.0001