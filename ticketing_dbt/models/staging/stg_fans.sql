-- Staging: користувачі (фанати)
-- 1) прибираємо дублікати (ROW_NUMBER), 2) обробляємо пусті email, 3) приводимо типи
with source as (
    select * from {{ source('raw_ticketing', 'fans') }}
),

deduplicated as (
    select
        *,
        row_number() over (partition by fan_id order by registration_date) as row_num
    from source
),

renamed_and_cleaned as (
    select
        fan_id,
        full_name,
        -- Обробка пустих email-ів
        coalesce(lower(trim(email)), 'unknown@example.com') as email,
        phone,
        city,
        cast(registration_date as date) as registration_date
    from deduplicated
    where row_num = 1
)

select * from renamed_and_cleaned
