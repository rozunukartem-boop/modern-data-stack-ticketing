{{ config(materialized='table') }}

-- Факт: продажі квитків (аналог fct_orders з методички)
with stg_ticket_sales as (
    select * from {{ ref('stg_ticket_sales') }}
),

stg_fans as (
    select * from {{ ref('stg_fans') }}
),

stg_events as (
    select * from {{ ref('stg_events') }}
)

select
    s.sale_id,
    s.fan_id,
    s.event_id,
    e.venue_id,
    s.ticket_type,
    s.quantity,
    s.unit_price,
    e.base_price,
    -- Сума продажу = кількість квитків * ціна квитка
    s.quantity * s.unit_price       as total_amount,
    s.payment_method,
    s.status,
    s.created_at
from stg_ticket_sales s
-- Беремо тільки продажі існуючих фанатів і подій (Data Integrity)
join stg_fans   f on s.fan_id   = f.fan_id
join stg_events e on s.event_id = e.event_id
