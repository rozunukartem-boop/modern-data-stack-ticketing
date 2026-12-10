# Modern Data Stack: Квитковий оператор (Ticketing DWH)

End-to-end проєкт аналітичного сховища даних для квиткового оператора (концерти, матчі, вистави):
від генерації транзакційних даних до BI-дашборду та карти походження даних.

> Навчальний проєкт з дисципліни «Технології сховищ даних».
> Варіант 17 — Квитковий оператор.

## Що вміє проєкт

- **Extract & Load** — Python-генератор імітує OLTP-систему продажу квитків, зберігає дані в Data Lake (Parquet) і завантажує їх «як є» у PostgreSQL.
- **Transform** — dbt очищує дані (дублікати, NULL, некоректні ціни) і будує схему «Зірка» за Кімболом.
- **Orchestration** — Apache Airflow щодня запускає весь конвеєр і зупиняє його, якщо падають тести якості (Data Quality Gate).
- **BI** — Metabase підключений до вітрин і показує динаміку продажів та найактивніших фанатів.
- **Data Governance** — документація dbt генерується з коду, граф Data Lineage показує шлях кожної таблиці від джерела до вітрини.

| ЛР | Етап | Інструменти | Результат |
|----|------|-------------|-----------|
| №1 | Extract & Load | Python, Faker, pandas, Docker, PostgreSQL | Data Lake (Parquet) → схема `raw` |
| №2 | Transform | dbt Core, SQL, Jinja | staging (views) → marts «Зірка» (tables) у схемі `analytics` |
| №3 | Orchestration | Apache Airflow | DAG `raw → dbt run → dbt test`, щоденний розклад |
| №4 | BI & Governance | Metabase, dbt docs | Дашборд, документація, Data Lineage |

## Архітектура

```
┌───────────────────┐   ┌───────────────────┐   ┌──────────── DWH: PostgreSQL 15 (Docker) ────────────┐   ┌───────────┐
│ data_generator.py │   │     Data Lake     │   │ raw (as is) ─dbt─► staging (views) ─dbt─► marts      │   │ Metabase  │
│ Python + Faker    │──►│ data_lake/*.parquet──►│ load_to_dwh.py     очищення          «Зірка» (tables)│──►│ дашборди  │
└───────────────────┘   └───────────────────┘   └──────────────────────────────────────────────────────┘   └───────────┘
                     ▲─────────────── Apache Airflow: extract_and_load >> dbt_run >> dbt_test (@daily) ───────────────▲
```

## Модель даних

**Сирий шар `raw`** — 6 таблиць з навмисними проблемами якості:
`venues` (25), `events` (120), `fans` (1050, з них 50 дублікатів і ~10 % без email),
`ticket_sales` (5000), `refunds` (392, ~15 % без причини), `reviews` (1500, 20 % без коментаря).

**Схема «Зірка» `analytics`:**

```
                 dim_fans
                    │
  dim_venues ── dim_events ── fct_ticket_sales
                    │          fct_refunds
                    │          fct_reviews
```

| Вітрина | Тип | Опис |
|---------|-----|------|
| `fct_ticket_sales` | Факт | Продажі квитків, `total_amount = quantity * unit_price` |
| `fct_refunds` | Факт | Повернення, `days_to_refund` |
| `fct_reviews` | Факт | Відгуки, рейтинг 1–5 |
| `dim_fans` | Вимір | Фанати без дублікатів, порожні email → `unknown@example.com` |
| `dim_events` | Вимір | Події + назва і місто локації, ціна ≥ 0 |
| `dim_venues` | Вимір | Локації / стадіони |

## Якість даних (dbt tests)

28 тестів: `unique` і `not_null` для всіх ключів, `relationships` (факти → виміри), `accepted_values`
(статус продажу, рейтинг 1–5). У DAG Airflow тести — окремий крок `dbt_test_quality_gate` після трансформацій.

## Результати проєкту

**Динаміка продажів квитків (Metabase, Line chart)**

![Динаміка продажів квитків](images/metabase_sales_trend.png)

**Топ-5 фанатів за кількістю покупок (Metabase, Bar chart, JOIN `fct_ticket_sales` + `dim_fans`)**

![Топ-5 фанатів](images/metabase_top5_fans.png)

**Data Lineage (dbt docs): sources → staging → marts**

![Data Lineage](images/dbt_lineage.png)

**Успішний запуск конвеєра в Airflow (Graph)**

![Airflow DAG](images/airflow_dag_graph.png)

## Структура репозиторію

```
.
├── data_generator.py          # E: генерація 6 таблиць → data_lake/*.parquet
├── load_to_dwh.py             # L: data_lake → PostgreSQL, схема raw (ідемпотентний Full Load)
├── docker-compose.yml         # PostgreSQL 15 (DWH) + Metabase (BI)
├── requirements.txt
├── ticketing_dbt/             # T: dbt-проєкт
│   ├── dbt_project.yml
│   ├── profiles.example.yml   # шаблон підключення (profiles.yml — у .gitignore)
│   └── models/
│       ├── staging/           # src_ticketing.yml, stg_*.sql, schema.yml (тести)
│       └── marts/             # dim_*.sql, fct_*.sql, schema.yml (документація + тести)
├── airflow/dags/
│   ├── ticketing_pipeline.py  # DAG ticketing_elt_pipeline
│   └── scripts/               # копії data_generator.py та load_to_dwh.py для DAG
├── sql/                       # перевірочні запити та SQL-версії графіків Metabase
└── images/                    # скріншоти для README
```

## Як запустити

Потрібні: Python 3.9+, Docker Desktop, Git; для Airflow на Windows — WSL2.

```bash
# 1. Клонувати репозиторій
git clone https://github.com/rozunukartem-boop/modern-data-stack-ticketing/tree/main
cd modern-data-stack-ticketing

# 2. Віртуальне середовище
python -m venv venv
venv\Scripts\activate              # Windows (macOS / Linux: source venv/bin/activate)
pip install -r requirements.txt

# 3. Інфраструктура: DWH + Metabase
docker compose up -d

# 4. Extract & Load
python data_generator.py
python load_to_dwh.py

# 5. Transform + тести
cd ticketing_dbt
copy profiles.example.yml profiles.yml   # macOS / Linux: cp
dbt run  --profiles-dir .
dbt test --profiles-dir .

# 6. Документація та Data Lineage
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir . --port 8081
```

**Airflow** (у WSL2 / Linux, в окремому середовищі):

```bash
source ~/venvs/airflow/bin/activate
cd /mnt/c/.../modern-data-stack-ticketing
export AIRFLOW_HOME=~/airflow
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone      # http://localhost:8080, логін admin, пароль — у виводі терміналу
```

**Metabase:** http://localhost:3000 → PostgreSQL, Host `dwh_postgres` (ім'я сервісу в Docker-мережі),
Port `5432`, Database `ticketing_dwh`, User `admin`, Password `adminpassword`.

Облікові дані — лише для локального навчального середовища.

## Стек

Python · pandas · Faker · SQLAlchemy · PyArrow (Parquet) · PostgreSQL 15 · Docker Compose ·
dbt Core · Apache Airflow · Metabase · Git / GitHub
