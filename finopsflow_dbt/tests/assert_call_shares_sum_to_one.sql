select ChargeDate, sum(CallShare) as total_share
from {{ ref('cost_per_user_by_tier') }}
group by 1
having abs(sum(CallShare) - 1) > 0.000001