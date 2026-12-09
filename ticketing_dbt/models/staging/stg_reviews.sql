-- Staging: відгуки про події
with source as (
    select * from {{ source('raw_ticketing', 'reviews') }}
)

select
    review_id,
    event_id,
    fan_id,
    cast(rating as integer)                               as rating,
    comment,
    (comment is not null)                                 as has_comment,
    cast(review_date as timestamp)                        as reviewed_at
from source
where rating between 1 and 5
