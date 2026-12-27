select *
from {{ ref('focus_billing') }}
where BilledCost < 0
   or EffectiveCost < 0