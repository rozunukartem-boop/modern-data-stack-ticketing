{{ config(materialized='table') }}

-- Вимір: події (аналог dim_products з методички)
-- Денормалізуємо назву та місто локації, щоб у BI не потрібен був зайвий JOIN
with stg_events as (
    select * from {{ ref('stg_events') }}
),

stg_venues as (
    select * from {{ ref('stg_venues') }}
)

select
    e.event_id,
    e.event_name,
    e.category,
    e.event_date,
    e.base_price,
    e.venue_id,
    v.venue_name,
    v.city      as venue_city
from stg_events e
left join stg_venues v on e.venue_id = v.venue_id
