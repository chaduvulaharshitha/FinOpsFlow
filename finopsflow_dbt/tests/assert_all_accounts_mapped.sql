select distinct f.BillingAccountId
from {{ ref('focus_billing') }} f
left join {{ ref('account_business_unit') }} m
    on f.BillingAccountId = m.BillingAccountId
where m.BillingAccountId is null