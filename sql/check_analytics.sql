-- Перевірочні запити до шару analytics (ЛР №2) — для скріншотів у звіті.
-- Запуск (PowerShell): Get-Content sql/check_analytics.sql | docker exec -i ticketing_dwh psql -U admin -d ticketing_dwh

-- 1. Об'єкти, створені dbt у схемі analytics (VIEW = staging, BASE TABLE = marts)
SELECT table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'analytics'
ORDER BY table_type, table_name;

-- 2. Очищення fans: raw (з дублікатами та NULL) vs analytics
SELECT 'raw.fans'            AS layer, COUNT(*) AS rows, COUNT(DISTINCT fan_id) AS unique_ids,
       COUNT(*) FILTER (WHERE email IS NULL) AS null_emails
FROM raw.fans
UNION ALL
SELECT 'analytics.dim_fans', COUNT(*), COUNT(DISTINCT fan_id),
       COUNT(*) FILTER (WHERE email IS NULL)
FROM analytics.dim_fans;

-- 3. Вимір подій з денормалізованою локацією
SELECT event_id, event_name, category, base_price, venue_name, venue_city
FROM analytics.dim_events
ORDER BY event_id
LIMIT 5;

-- 4. Факт продажів із розрахованою сумою total_amount = quantity * unit_price
SELECT sale_id, fan_id, event_id, ticket_type, quantity, unit_price, total_amount, created_at
FROM analytics.fct_ticket_sales
ORDER BY sale_id
LIMIT 5;

-- 5. Виручка за категоріями подій (приклад аналітичного запиту до «Зірки»)
SELECT e.category,
       COUNT(*)                 AS sales,
       SUM(s.quantity)          AS tickets,
       SUM(s.total_amount)      AS revenue
FROM analytics.fct_ticket_sales s
JOIN analytics.dim_events e ON s.event_id = e.event_id
WHERE s.status = 'completed'
GROUP BY e.category
ORDER BY revenue DESC;
