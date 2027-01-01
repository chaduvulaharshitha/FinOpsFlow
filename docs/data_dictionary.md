# FinOpsFlow Data Dictionary

All data is synthetic. Period covered: 2026-09-01 to 2026-11-30.

## 1. Raw Tables (as loaded, unchanged)

### raw_aws_cur (5,000,000 rows, AWS Cost and Usage Report style)

| Column | Type | Meaning |
|---|---|---|
| line_item_usage_account_id | text | AWS account id |
| line_item_usage_start_date | timestamp | Start of the usage hour |
| line_item_product_code | text | AWS service (AmazonEC2, AmazonS3, AmazonRDS, AWSLambda, AmazonCloudFront) |
| line_item_resource_id | text | Resource that generated the charge |
| product_region | text | AWS region |
| line_item_line_item_type | text | Usage, SavingsPlanCoveredUsage or DiscountedUsage |
| line_item_usage_amount | number | Quantity used |
| line_item_unblended_cost | number | Cost as billed |
| savings_plan_effective_cost | number | Cost after savings plan discount |

### raw_azure_billing (5,000,000 rows, Azure cost export style)

| Column | Type | Meaning |
|---|---|---|
| Date | date | Day of the charge |
| SubscriptionId | text | Azure subscription id |
| MeterCategory | text | Azure service (Virtual Machines, Storage, SQL Database, Functions, Content Delivery Network) |
| ResourceId | text | Resource that generated the charge |
| ResourceLocation | text | Azure region |
| ChargeType | text | Usage or Purchase |
| Quantity | number | Quantity used |
| CostInBillingCurrency | number | Cost as billed |
| EffectivePrice | number | Price per unit after discounts |

## 2. FOCUS Table: focus_billing (10,000,000 rows)

| FOCUS column | AWS source | Azure source | Meaning |
|---|---|---|---|
| ProviderName | fixed 'AWS' | fixed 'Azure' | Cloud provider |
| BillingAccountId | line_item_usage_account_id | SubscriptionId | Account that is billed |
| BillingCurrency | fixed 'USD' | fixed 'USD' | Currency of costs |
| ChargePeriodStart | line_item_usage_start_date | Date (cast to timestamp) | Start of the charge period |
| ChargeCategory | mapped from line_item_line_item_type | mapped from ChargeType | Usage, Purchase or Adjustment |
| ServiceName | line_item_product_code | MeterCategory | Provider's own service name |
| ServiceCategory | mapped from product code | mapped from MeterCategory | Compute, Storage, Databases or Networking |
| RegionId | product_region | ResourceLocation | Region of the resource |
| ResourceId | line_item_resource_id | ResourceId | Resource id |
| ConsumedQuantity | line_item_usage_amount | Quantity | Amount of usage |
| BilledCost | line_item_unblended_cost | CostInBillingCurrency | Cost as billed |
| EffectiveCost | savings_plan_effective_cost | Quantity x EffectivePrice | Cost after discounts |

### Service category mapping

| ServiceCategory | AWS | Azure |
|---|---|---|
| Compute | AmazonEC2, AWSLambda | Virtual Machines, Functions |
| Storage | AmazonS3 | Storage |
| Databases | AmazonRDS | SQL Database |
| Networking | AmazonCloudFront | Content Delivery Network |

## 3. Summary Tables (built by dbt from focus_billing)

| Table | One row per | Main columns |
|---|---|---|
| daily_cost_by_account | day, cloud, account | ChargeDate, ProviderName, BillingAccountId, BilledCost, EffectiveCost, ChargeLines |
| daily_cost_by_service | day, cloud, service | ChargeDate, ProviderName, ServiceCategory, ServiceName, BilledCost, EffectiveCost, ConsumedQuantity, ChargeLines |
| monthly_cost_summary | month, cloud, category | ChargeMonth, ProviderName, ServiceCategory, BilledCost, EffectiveCost, ChargeLines, PctOfMonth |

## 4. Known Facts About the Data

- EffectiveCost is never higher than BilledCost.
- An EC2 cost spike (about 8 times normal) is planted on 2026-10-16 for anomaly detection.


## 5. User Activity and Reference Data (Week 3)

### raw_daily_active_users (273 rows, from scripts/generate_dau.py)

One row per day and plan tier, from 2026-09-01 to 2026-11-30. Synthetic, with a fixed random seed.

| Column | Type | Meaning |
|---|---|---|
| ActivityDate | date | Day of the activity |
| PlanTier | text | Free, Standard or Premium |
| ActiveUsers | integer | Distinct active users that day |
| ApiCalls | integer | Requests made by those users, used to allocate cost |

Patterns in the data: about 0.4% daily user growth, weekends at 75 to 80% of a weekday, and calls per user of about 20 (Free), 60 (Standard) and 150 (Premium).

### account_business_unit (9 rows, dbt seed)

| Column | Meaning |
|---|---|
| BillingAccountId | AWS account id or Azure subscription id |
| ProviderName | AWS or Azure |
| AccountLabel | Readable name |
| BusinessUnit | Customer App, Data Platform or Shared Services |
| Environment | Production or Non-production |


## 6. Unit Economics Models (Week 3)

| Table | One row per | Main columns |
|---|---|---|
| stg_daily_active_users (view) | day and plan tier | ActivityDate, PlanTier, ActiveUsers, ApiCalls, CallsPerUser |
| daily_cost_by_business_unit | day, cloud, business unit, environment | ChargeDate, ProviderName, BusinessUnit, Environment, BilledCost, EffectiveCost |
| unit_economics_daily | day | ChargeDate, EffectiveCost, ActiveUsers, PremiumUsers, ApiCalls, CostPerUser, CostPer1kApiCalls, Prev7DayAvgCostPerUser, PctVsPrev7Days |

CostPerUser = EffectiveCost / total active users. PctVsPrev7Days compares a day's cost per user with the average of the previous 7 days. On 2026-10-16 it jumps by roughly 60 to 80 percent, because the planted EC2 cost spike happens while users stay normal.


## 7. Cost Allocation Models (Week 3, Day 17)

### allocation_policy (3 rows, dbt seed)

| BusinessUnit | PctCostedToUsers | Rationale |
|---|---|---|
| Customer App | 100 | The product users interact with |
| Shared Services | 100 | Shared logging, networking and security |
| Data Platform | 30 | Assumption: 30 percent supports user-facing features |

### Models

| Table | One row per | Meaning |
|---|---|---|
| allocated_cost_daily | day and business unit | EffectiveCost and UserFacingCost (cost x policy percentage) |
| cost_per_user_by_tier | day and plan tier | CallShare, AllocatedCost, CostPerUser, CostPer1kApiCalls |

Method: UserFacingCost of the day is split across plan tiers by their share of API calls. CostPerUser = AllocatedCost / ActiveUsers of the tier. The allocation percentage for Data Platform is an assumption and can be changed in the seed file.


## 8. Unit Economics Validation (Week 3, Day 18)

### Objective

Validate the cost-per-user calculations across Free, Standard and Premium subscription tiers.

### Source Tables

| Table | Purpose |
|---|---|
| allocated_cost_daily | Daily cost allocation by business unit |
| cost_per_user_by_tier | Daily cost per user for each subscription tier |

### Business Metrics

| Metric | Calculation |
|---|---|
| CallShare | Tier API Calls / Total API Calls |
| AllocatedCost | UserFacingCost x CallShare |
| CostPerUser | AllocatedCost / ActiveUsers |
| CostPer1kApiCalls | AllocatedCost x 1000 / ApiCalls |

### Validation

- 91 days of activity data.
- 3 subscription tiers.
- 273 expected tier-level records.
- No missing cost-per-user values.
- No negative allocated costs.
- Daily allocation shares must add up to 100%.
- Total allocated cost must match the user-facing cost pool.

### Business Analysis

Free, Standard and Premium users have different resource consumption patterns.

API-call-based allocation provides a more representative estimate of the cost of supporting each subscription tier.

October 16, 2026 is investigated as a planted cloud cost spike.

### Python Verification

Script: scripts/analyze_unit_economics.py

Output: docs/day18_unit_economics_report.txt

Purpose: Analyse unit economics, validate data quality, compare tier costs and reconcile allocated costs.
