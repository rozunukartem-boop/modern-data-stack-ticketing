-- Перевірочні запити до сирого шару (raw) — для скріншотів у звіті.
-- Запуск (PowerShell): Get-Content sql/check_raw.sql | docker exec -i ticketing_dwh psql -U admin -d ticketing_dwh
-- Запуск (bash/cmd):   docker exec -i ticketing_dwh psql -U admin -d ticketing_dwh < sql/check_raw.sql

-- 1. Список таблиць у схемі raw
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'raw'
ORDER BY table_name;

-- 2. Кількість рядків у кожній таблиці
SELECT 'venues' AS table_name, COUNT(*) AS rows FROM raw.venues
UNION ALL SELECT 'events',       COUNT(*) FROM raw.events
UNION ALL SELECT 'fans',         COUNT(*) FROM raw.fans
UNION ALL SELECT 'ticket_sales', COUNT(*) FROM raw.ticket_sales
UNION ALL SELECT 'refunds',      COUNT(*) FROM raw.refunds
UNION ALL SELECT 'reviews',      COUNT(*) FROM raw.reviews;

-- 3. Перші записи таблиці reviews
SELECT review_id, event_id, fan_id, rating, comment
FROM raw.reviews
ORDER BY review_id
LIMIT 10;

-- 4. "Брудні" дані збережено as is: частка NULL у reviews.comment (~20%)
SELECT COUNT(*)                                            AS total_reviews,
       COUNT(*) FILTER (WHERE comment IS NULL)             AS null_comments,
       ROUND(100.0 * COUNT(*) FILTER (WHERE comment IS NULL) / COUNT(*), 1) AS null_pct
FROM raw.reviews;

-- 5. NULL email та дублікати у fans
SELECT COUNT(*)                                AS total_rows,
       COUNT(DISTINCT fan_id)                  AS unique_fans,
       COUNT(*) - COUNT(DISTINCT fan_id)       AS duplicates,
       COUNT(*) FILTER (WHERE email IS NULL)   AS null_emails
FROM raw.fans;

-- 6. Розподіл рейтингів у відгуках
SELECT rating, COUNT(*) AS cnt
FROM raw.reviews
GROUP BY rating
ORDER BY rating;
