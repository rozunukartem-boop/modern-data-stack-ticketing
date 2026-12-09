# Modern Data Stack: Квитковий оператор (Ticketing DWH)

Проєкт з дисципліни «Технології сховищ даних».
**Варіант 17 — Квитковий оператор.**

Лабораторна робота №1 — **Побудова шару Data Lake та Ingestion (E & L)**: генерація імітаційних
транзакційних даних (OLTP), збереження їх у Data Lake (Parquet) та завантаження «як є» у сирий
шар `raw` аналітичного сховища PostgreSQL, розгорнутого в Docker.

## Архітектура

```
┌──────────────────────┐     ┌──────────────────────┐     ┌───────────────────────────────┐
│  data_generator.py   │     │      Data Lake       │     │  DWH: PostgreSQL 15 (Docker)  │
│  Python + Faker      │ ──► │  data_lake/*.parquet │ ──► │  схема raw (дані as is)       │
│  (імітація OLTP, E)  │     │  (сирі файли)        │     │  load_to_dwh.py (L)           │
└──────────────────────┘     └──────────────────────┘     └───────────────────────────────┘
```

Підхід **ELT**: дані спочатку видобуваються (E) і завантажуються (L) без змін,
а трансформація (T) виконуватиметься всередині сховища на наступних етапах (dbt, ЛР №2).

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

## Структура репозиторію

```
.
├── data_generator.py     # E: генерація 6 таблиць → data_lake/*.parquet
├── load_to_dwh.py        # L: data_lake → PostgreSQL, схема raw (Full Load)
├── docker-compose.yml    # локальне DWH (PostgreSQL 15)
├── sql/check_raw.sql     # перевірочні запити до raw-шару
├── requirements.txt      # залежності Python
└── .gitignore
```

## Як запустити

Потрібні: Python 3.9+, Docker Desktop, Git.

```bash
# 1. Клонувати репозиторій
git clone https://github.com/rozunukartem-boop/modern-data-stack-ticketing.git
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

# 5. Перевірити результат
# PowerShell:
Get-Content sql/check_raw.sql | docker exec -i ticketing_dwh psql -U admin -d ticketing_dwh
# bash / cmd:
# docker exec -i ticketing_dwh psql -U admin -d ticketing_dwh < sql/check_raw.sql
```

Параметри підключення: `localhost:5432`, БД `ticketing_dwh`, користувач `admin`, пароль `adminpassword`
(лише для локального навчального середовища). Рядок підключення можна перевизначити змінною `DWH_URL`.

Завантаження ідемпотентне: `to_sql(..., if_exists="replace")` повністю перезаписує таблиці,
тому скрипт можна запускати повторно без дублювання даних.

## Стек

Python · pandas · Faker · SQLAlchemy · psycopg2 · PyArrow (Parquet) · PostgreSQL 15 · Docker Compose
