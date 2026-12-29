{{ config(materialized='view') }}

select
    cast(ActivityDate as date) as ActivityDate,
    PlanTier,
    ActiveUsers,
    ApiCalls,
    round(1.0 * ApiCalls / ActiveUsers, 1) as CallsPerUser
from {{ source('raw', 'raw_daily_active_users') }}