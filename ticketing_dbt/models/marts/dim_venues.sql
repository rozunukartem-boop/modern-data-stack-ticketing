{{ config(materialized='table') }}

-- Вимір: локації / стадіони
with stg_venues as (
    select * from {{ ref('stg_venues') }}
)

select
    venue_id,
    venue_name,
    venue_type,
    city,
    address,
    capacity
from stg_venues
