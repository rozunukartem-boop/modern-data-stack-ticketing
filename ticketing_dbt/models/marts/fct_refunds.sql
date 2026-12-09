{{ config(materialized='table') }}

-- Факт: повернення квитків
with stg_refunds as (
    select * from {{ ref('stg_refunds') }}
),

stg_ticket_sales as (
    select * from {{ ref('stg_ticket_sales') }}
)

select
    r.refund_id,
    r.sale_id,
    r.fan_id,
    r.event_id,
    r.refund_amount,
    r.reason,
    r.refunded_at,
    s.created_at                                   as sold_at,
    -- Скільки днів минуло від покупки до повернення
    extract(day from r.refunded_at - s.created_at) as days_to_refund
from stg_refunds r
join stg_ticket_sales s on r.sale_id = s.sale_id
