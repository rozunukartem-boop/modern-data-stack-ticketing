{{ config(materialized='table') }}

-- Факт: відгуки про події
with stg_reviews as (
    select * from {{ ref('stg_reviews') }}
),

stg_fans as (
    select * from {{ ref('stg_fans') }}
),

stg_events as (
    select * from {{ ref('stg_events') }}
)

select
    r.review_id,
    r.event_id,
    r.fan_id,
    r.rating,
    r.comment,
    r.has_comment,
    r.reviewed_at
from stg_reviews r
join stg_fans   f on r.fan_id   = f.fan_id
join stg_events e on r.event_id = e.event_id
