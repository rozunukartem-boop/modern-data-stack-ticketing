-- Staging: продажі квитків (аналог stg_orders з методички)
with source as (
    select * from {{ source('raw_ticketing', 'ticket_sales') }}
)

select
    sale_id,
    fan_id,
    event_id,
    ticket_type,
    cast(quantity as integer)                             as quantity,
    cast(greatest(unit_price, 0) as numeric(12, 2))       as unit_price,
    payment_method,
    status,
    cast(sale_date as timestamp)                          as created_at
from source
