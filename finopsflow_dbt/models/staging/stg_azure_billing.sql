{{ config(materialized='view') }}

select
    'Azure' as ProviderName,
    SubscriptionId as BillingAccountId,
    'USD' as BillingCurrency,
    cast("Date" as timestamp) as ChargePeriodStart,
    case ChargeType
        when 'Usage' then 'Usage'
        when 'Purchase' then 'Purchase'
        else 'Adjustment'
    end as ChargeCategory,
    MeterCategory as ServiceName,
    case MeterCategory
        when 'Virtual Machines' then 'Compute'
        when 'Functions' then 'Compute'
        when 'Storage' then 'Storage'
        when 'SQL Database' then 'Databases'
        when 'Content Delivery Network' then 'Networking'
        else 'Other'
    end as ServiceCategory,
    ResourceLocation as RegionId,
    ResourceId as ResourceId,
    Quantity as ConsumedQuantity,
    CostInBillingCurrency as BilledCost,
    round(Quantity * EffectivePrice, 6) as EffectiveCost
from {{ source('raw', 'raw_azure_billing') }}