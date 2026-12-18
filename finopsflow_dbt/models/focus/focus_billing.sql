{{ config(materialized='table') }}

select * from {{ ref('stg_aws_cur') }}
union all
select * from {{ ref('stg_azure_billing') }}