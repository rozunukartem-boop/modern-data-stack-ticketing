-- Staging: локації / стадіони
with source as (
    select * from {{ source('raw_ticketing', 'venues') }}
)

select
    venue_id,
    venue_name,
    venue_type,
    city,
    address,
    cast(capacity as integer) as capacity
from source
