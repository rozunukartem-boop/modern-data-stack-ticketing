# Modern Data Stack: Квитковий оператор (Ticketing DWH)

Навчальний проєкт з дисципліни «Технології сховищ даних».
**Варіант 17 — Квитковий оператор.**

| ЛР | Етап | Що зроблено |
|----|------|-------------|
| №1 | Extract & Load | Генерація OLTP-даних (Faker) → Data Lake (Parquet) → схема `raw` у PostgreSQL (Docker) |
| №2 | Transform (dbt) | Очищення у staging-шарі та схема «Зірка» (вимірів і фактів) у схемі `analytics` |

## Архітектура

```
┌────────────────────┐   ┌────────────────────┐   ┌──────────────── DWH: PostgreSQL 15 (Docker) ────────────────┐
│ data_generator.py  │   │     Data Lake      │   │  raw (as is)  ──dbt──►  staging (views)  ──dbt──►  marts   │
│ Python + Faker (E) │──►│ data_lake/*.parquet│──►│  load_to_dwh.py (L)     очищення          «Зірка» (tables)  │
└────────────────────┘   └────────────────────┘   └──────────────────────────────────────────────────────────────┘
```

Підхід **ELT**: дані спочатку видобуваються (E) і завантажуються (L) без змін у схему `raw`,
а трансформація (T) виконується всередині сховища за допомогою **dbt** (схема `analytics`).

## Модель даних (схема `raw`)

| Таблиця        | Тип    | Опис                          | Ключові поля                                            |
|----------------|--------|-------------------------------|---------------------------------------------------------|
| `venues`       | Вимір  | Локації / стадіони            | `venue_id`, `venue_type`, `city`, `capacity`            |
| `events`       | Вимір  | Події                         | `event_id`, `venue_id` → venues, `category`, `event_date`, `base_price` |
| `fans`         | Вимір  | Користувачі                   | `fan_id`, `full_name`, `email`, `city`                  |
| `ticket_sales` | Факт   | Продажі квитків               | `sale_id`, `fan_id`, `event_id`, `quantity`, `total_amount`, `status` |
| `refunds`      | Факт   | Повернення квитків            | `refund_id`, `sale_id` → ticket_sales, `refund_amount`, `reason` |
| `reviews`      | Факт   | Відгуки про події             | `review_id`, `event_id`, `fan_id`, `rating` (1–5), `comment` |

Навмисні проблеми якості даних (для очищення в ЛР №2):
- ~10 % `fans.email` = NULL;
- ~5 % дублікатів рядків у `fans`;
- 20 % `reviews.comment` = NULL;
- ~15 % `refunds.reason` = NULL.

## dbt-проєкт `ticketing_dbt` (ЛР №2)

```
ticketing_dbt/
├── dbt_project.yml            # налаштування: staging → view, marts → table
├── profiles.example.yml       # шаблон підключення (скопіювати як profiles.yml)
└── models/
    ├── staging/               # легке очищення «сирих» даних
    │   ├── src_ticketing.yml  # опис джерел (схема raw)
    │   ├── stg_fans.sql       # дедуплікація (ROW_NUMBER), NULL email → unknown@example.com
    │   ├── stg_venues.sql
    │   ├── stg_events.sql     # ціна не менша за 0
    │   ├── stg_ticket_sales.sql
    │   ├── stg_refunds.sql    # NULL причина → «Не вказано»
    │   └── stg_reviews.sql    # рейтинг 1–5, ознака has_comment
    └── marts/                 # схема «Зірка» за Кімболом
        ├── dim_fans.sql
        ├── dim_venues.sql
        ├── dim_events.sql     # + назва та місто локації
        ├── fct_ticket_sales.sql   # total_amount = quantity * unit_price
        ├── fct_refunds.sql        # + days_to_refund
        └── fct_reviews.sql
```

**Схема «Зірка»:** у центрі — факти `fct_ticket_sales`, `fct_refunds`, `fct_reviews`;
навколо — виміри `dim_fans`, `dim_events`, `dim_venues`.

Запуск трансформацій:

```bash
cd ticketing_dbt
copy profiles.example.yml profiles.yml     # Windows (macOS/Linux: cp)
dbt debug --profiles-dir .
dbt run   --profiles-dir .
```

## Структура репозиторію

```
.
├── data_generator.py     # E: генерація 6 таблиць → data_lake/*.parquet
├── load_to_dwh.py        # L: data_lake → PostgreSQL, схема raw (Full Load)
├── docker-compose.yml    # локальне DWH (PostgreSQL 15)
├── ticketing_dbt/        # T: dbt-моделі (staging + marts)
├── sql/check_raw.sql     # перевірочні запити до raw-шару
├── sql/check_analytics.sql  # перевірочні запити до analytics-шару
├── requirements.txt      # залежності Python
└── .gitignore
```

## Як запустити

Потрібні: Python 3.9+, Docker Desktop, Git.

```bash
# 1. Клонувати репозиторій
git https://github.com/rozunukartem-boop/modern-data-stack-ticketing
cd modern-data-stack-ticketing

# 2. Віртуальне середовище та залежності
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

# 3. Підняти сховище
docker compose up -d

# 4. Згенерувати дані (Data Lake) та завантажити їх у DWH
python data_generator.py
python load_to_dwh.py

# 5. Трансформації dbt
cd ticketing_dbt
copy profiles.example.yml profiles.yml
dbt run --profiles-dir .
cd ..

# 6. Перевірити результат
# PowerShell:
Get-Content sql/check_raw.sql | docker exec -i ticketing_dwh psql -U admin -d ticketing_dwh
# bash / cmd:
# docker exec -i ticketing_dwh psql -U admin -d ticketing_dwh < sql/check_raw.sql
```

Параметри підключення: `localhost:5432`, БД `ticketing_dwh`, користувач `admin`, пароль `adminpassword`
(лише для локального навчального середовища). Рядок підключення можна перевизначити змінною `DWH_URL`.

Завантаження ідемпотентне (Full Load): нова таблиця створюється, наявна очищується `TRUNCATE`
і заповнюється заново, тому скрипт можна запускати повторно без дублювання даних
(і без конфлікту з view dbt, які посилаються на raw-таблиці).

## Стек

Python · pandas · Faker · SQLAlchemy · psycopg2 · PyArrow (Parquet) · PostgreSQL 15 · Docker Compose · dbt Core
