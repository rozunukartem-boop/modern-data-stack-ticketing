{{ config(materialized='table') }}

-- Вимір: користувачі (фанати)
with stg_fans as (
    select * from {{ ref('stg_fans') }}
)

select
    fan_id,
    full_name,
    email,
    phone,
    city,
    registration_date
from stg_fans
