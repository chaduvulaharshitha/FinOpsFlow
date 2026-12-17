select *
from {{ ref('focus_billing') }}
where ChargePeriodStart < timestamp '2026-09-01'
   or ChargePeriodStart >= timestamp '2026-12-01'