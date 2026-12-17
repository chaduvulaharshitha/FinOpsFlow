{{ config(materialized='table') }}

select * from {{ ref('stg_aws_cur') }}
union all
select * from {{ ref('stg_azure_billing') }}
version: 2

models:
  - name: focus_billing
    description: "AWS and Azure billing in one FOCUS-style table, one row per charge line."
    columns:
      - name: ProviderName
        description: "Cloud provider, AWS or Azure."
        data_tests:
          - not_null
          - accepted_values:
              values: ['AWS', 'Azure']

      - name: BillingAccountId
        description: "AWS account id or Azure subscription id."
        data_tests:
          - not_null

      - name: BillingCurrency
        description: "Currency of the cost columns."
        data_tests:
          - not_null
          - accepted_values:
              values: ['USD']

      - name: ChargePeriodStart
        description: "Start of the period the charge applies to."
        data_tests:
          - not_null

      - name: ChargeCategory
        description: "Usage, Purchase or Adjustment."
        data_tests:
          - not_null
          - accepted_values:
              values: ['Usage', 'Purchase', 'Adjustment']

      - name: ServiceName
        description: "Provider's own service name."
        data_tests:
          - not_null

      - name: ServiceCategory
        description: "Standard group: Compute, Storage, Databases or Networking."
        data_tests:
          - not_null
          - accepted_values:
              values: ['Compute', 'Storage', 'Databases', 'Networking']

      - name: RegionId
        description: "Region where the resource ran."
        data_tests:
          - not_null

      - name: ResourceId
        description: "Resource that generated the charge."
        data_tests:
          - not_null

      - name: ConsumedQuantity
        description: "Amount of usage."
        data_tests:
          - not_null

      - name: BilledCost
        description: "Cost as billed by the provider."
        data_tests:
          - not_null

      - name: EffectiveCost
        description: "Cost after discounts."
        data_tests:
          - not_null