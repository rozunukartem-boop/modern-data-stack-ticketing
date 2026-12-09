-- Staging: події (аналог stg_products з методички)
-- Очищення цін: ціна не може бути меншою за 0, події без ціни відкидаємо
with source as (
    select * from {{ source('raw_ticketing', 'events') }}
)

select
    event_id,
    venue_id,
    event_name,
    category,
    cast(event_date as timestamp)                         as event_date,
    cast(greatest(base_price, 0) as numeric(12, 2))       as base_price
from source
where base_price is not null
