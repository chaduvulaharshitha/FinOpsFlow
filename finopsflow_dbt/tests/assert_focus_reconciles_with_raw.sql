with raw_totals as (
    select
        (select count(*) from {{ source('raw', 'raw_aws_cur') }})
        + (select count(*) from {{ source('raw', 'raw_azure_billing') }}) as raw_rows,
        (select sum(line_item_unblended_cost) from {{ source('raw', 'raw_aws_cur') }})
        + (select sum(CostInBillingCurrency) from {{ source('raw', 'raw_azure_billing') }}) as raw_billed,
        (select sum(savings_plan_effective_cost) from {{ source('raw', 'raw_aws_cur') }})
        + (select sum(round(Quantity * EffectivePrice, 6)) from {{ source('raw', 'raw_azure_billing') }}) as raw_effective
),

focus_totals as (
    select
        count(*) as focus_rows,
        sum(BilledCost) as focus_billed,
        sum(EffectiveCost) as focus_effective
    from {{ ref('focus_billing') }}
)

select *
from raw_totals, focus_totals
where raw_rows <> focus_rows
   or abs(raw_billed - focus_billed) > 0.1
   or abs(raw_effective - focus_effective) > 0.1