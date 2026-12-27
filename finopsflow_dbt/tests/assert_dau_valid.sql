select ActivityDate, count(*) as tier_rows
from {{ source('raw', 'raw_daily_active_users') }}
group by ActivityDate
having count(*) <> 3
    or min(ActiveUsers) <= 0
    or min(ApiCalls) <= 0