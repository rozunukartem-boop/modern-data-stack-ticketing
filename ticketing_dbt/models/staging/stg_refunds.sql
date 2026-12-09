-- Staging: повернення квитків
with source as (
    select * from {{ source('raw_ticketing', 'refunds') }}
)

select
    refund_id,
    sale_id,
    fan_id,
    event_id,
    cast(refund_amount as numeric(12, 2))                 as refund_amount,
    cast(refund_date as timestamp)                        as refunded_at,
    -- Пуста причина -> явне значення
    coalesce(reason, 'Не вказано')                        as reason
from source
