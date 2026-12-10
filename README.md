# Modern Data Stack: Квитковий оператор (Ticketing DWH)

Навчальний проєкт з дисципліни «Технології сховищ даних».
**Варіант 17 — Квитковий оператор.**

| ЛР | Етап | Що зроблено |
|----|------|-------------|
| №1 | Extract & Load | Генерація OLTP-даних (Faker) → Data Lake (Parquet) → схема `raw` у PostgreSQL (Docker) |
| №2 | Transform (dbt) | Очищення у staging-шарі та схема «Зірка» (вимірів і фактів) у схемі `analytics` |
| №3 | Orchestration | DAG Apache Airflow: raw → `dbt run` → `dbt test` (Data Quality Gate), щоденний запуск |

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

## Оркестрація: Apache Airflow (ЛР №3)

DAG `ticketing_elt_pipeline` (`airflow/dags/ticketing_pipeline.py`) запускається щодня (`@daily`):

```
extract_and_load_raw_data  >>  dbt_run_transformations  >>  dbt_test_quality_gate
   (PythonOperator)              (BashOperator)                (BashOperator)
   генерація → Data Lake → raw   dbt run: staging + marts       dbt test: 14 тестів якості
```

**Data Quality Gate.** `ticketing_dbt/models/staging/schema.yml` містить тести:
`unique` / `not_null` для ключів (`stg_fans.fan_id`, `stg_ticket_sales.sale_id`, …),
`relationships` (продажі → фанати, події → локації), `accepted_values` (статус продажу, рейтинг 1–5).
Якщо якийсь тест падає, задача стає червоною (Failed) — «погані» дані не проходять далі непоміченими.

![Успішний запуск DAG (Graph)](images/airflow_dag_graph.png)

Запуск (Airflow працює в Linux, тому на Windows — через WSL2):

```bash
source ~/venvs/airflow/bin/activate
cd /mnt/c/.../modern-data-stack-ticketing
export AIRFLOW_HOME=~/airflow
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone          # UI: http://localhost:8080, логін admin, пароль — у виводі терміналу
```

## Структура репозиторію

```
.
├── data_generator.py     # E: генерація 6 таблиць → data_lake/*.parquet
├── load_to_dwh.py        # L: data_lake → PostgreSQL, схема raw (Full Load)
├── docker-compose.yml    # локальне DWH (PostgreSQL 15)
├── ticketing_dbt/        # T: dbt-моделі (staging + marts) і тести (schema.yml)
├── airflow/dags/         # оркестрація: DAG + копії скриптів ЛР №1 у scripts/
├── images/               # скріншоти для README
├── sql/check_raw.sql     # перевірочні запити до raw-шару
├── sql/check_analytics.sql  # перевірочні запити до analytics-шару
├── requirements.txt      # залежності Python
└── .gitignore
```

## Як запустити

Потрібні: Python 3.9+, Docker Desktop, Git.

```bash
# 1. Клонувати репозиторій
git clone https://github.com/rozunukartem-boop/modern-data-stack-ticketing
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

Python · pandas · Faker · SQLAlchemy · psycopg2 · PyArrow (Parquet) · PostgreSQL 15 · Docker Compose · dbt Core · Apache Airflow
