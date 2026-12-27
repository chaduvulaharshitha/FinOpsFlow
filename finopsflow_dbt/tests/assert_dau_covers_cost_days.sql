select c.ChargeDate
from (select distinct ChargeDate from {{ ref('daily_cost_by_service') }}) c
left join (
    select distinct ActivityDate from {{ source('raw', 'raw_daily_active_users') }}
) d on c.ChargeDate = d.ActivityDate
where d.ActivityDate is null