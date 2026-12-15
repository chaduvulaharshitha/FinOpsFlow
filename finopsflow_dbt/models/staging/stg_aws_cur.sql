{{ config(materialized='view') }}

select
    'AWS' as ProviderName,
    line_item_usage_account_id as BillingAccountId,
    'USD' as BillingCurrency,
    line_item_usage_start_date as ChargePeriodStart,
    case line_item_line_item_type
        when 'Usage' then 'Usage'
        when 'SavingsPlanCoveredUsage' then 'Usage'
        when 'DiscountedUsage' then 'Usage'
        else 'Adjustment'
    end as ChargeCategory,
    line_item_product_code as ServiceName,
    case line_item_product_code
        when 'AmazonEC2' then 'Compute'
        when 'AWSLambda' then 'Compute'
        when 'AmazonS3' then 'Storage'
        when 'AmazonRDS' then 'Databases'
        when 'AmazonCloudFront' then 'Networking'
        else 'Other'
    end as ServiceCategory,
    product_region as RegionId,
    line_item_resource_id as ResourceId,
    line_item_usage_amount as ConsumedQuantity,
    line_item_unblended_cost as BilledCost,
    savings_plan_effective_cost as EffectiveCost
from {{ source('raw', 'raw_aws_cur') }}