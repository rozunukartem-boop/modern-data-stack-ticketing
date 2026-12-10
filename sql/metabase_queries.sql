-- SQL-версії графіків Metabase (ЛР №4).
-- У Metabase: New -> SQL query -> база "Ticketing DWH". Можна використати замість конструктора
-- або для перевірки, що конструктор порахував правильно.

-- Графік 1. «Динаміка продажів квитків» (Line): кількість продажів по місяцях
SELECT date_trunc('month', created_at)::date AS month,
       COUNT(*)                              AS sales_count
FROM analytics.fct_ticket_sales
GROUP BY 1
ORDER BY 1;

-- Графік 2. «Топ-5 фанатів за кількістю покупок» (Bar): JOIN фактів з виміром фанатів
SELECT f.full_name,
       COUNT(*)            AS purchases,
       SUM(s.total_amount) AS total_spent
FROM analytics.fct_ticket_sales s
JOIN analytics.dim_fans f ON s.fan_id = f.fan_id
GROUP BY f.full_name
ORDER BY purchases DESC, total_spent DESC
LIMIT 5;
