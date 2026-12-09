"""
load_to_dwh.py — Load (L)
Завантажує сирі Parquet-файли з Data Lake у схему raw сховища PostgreSQL (Docker).

Дані вантажаться "як є" (as is) — без очищення. Завантаження ідемпотентне (Full Load):
  - якщо таблиці ще немає — вона створюється (if_exists='replace');
  - якщо таблиця вже є — вона очищується (TRUNCATE) і заповнюється заново (append).
TRUNCATE замість DROP потрібен, бо після ЛР №2 на raw-таблиці посилаються view dbt
(DROP TABLE на них падає з помилкою DependentObjectsStillExist).
Тому скрипт можна безпечно запускати повторно.

Якщо папки data_lake/ ще немає — дані спочатку генеруються.
"""

import os

import pandas as pd
from sqlalchemy import create_engine, inspect, text

from data_generator import DATA_LAKE_DIR, generate_all, save_to_data_lake

# Рядок підключення (значення з docker-compose.yml). Можна перевизначити змінною середовища.
DB_URL = os.getenv("DWH_URL", "postgresql+psycopg2://admin:adminpassword@localhost:5432/ticketing_dwh")
RAW_SCHEMA = "raw"

TABLES = ["venues", "events", "fans", "ticket_sales", "refunds", "reviews"]


def read_data_lake(folder=DATA_LAKE_DIR, regenerate=False):
    """Читає raw_*.parquet з Data Lake. Генерує їх, якщо файлів немає (або regenerate=True)."""
    missing = [t for t in TABLES
               if not os.path.exists(os.path.join(folder, f"raw_{t}.parquet"))]
    if regenerate or missing:
        print("Генеруємо свіжі дані у Data Lake...")
        save_to_data_lake(generate_all(), folder)

    return {t: pd.read_parquet(os.path.join(folder, f"raw_{t}.parquet")) for t in TABLES}


def load_data_to_dwh(data_lake_dir=DATA_LAKE_DIR, regenerate=False):
    """
    data_lake_dir — папка Data Lake з Parquet-файлами;
    regenerate    — спочатку згенерувати свіжі дані (використовується в Airflow, ЛР №3).
    """
    engine = create_engine(DB_URL)

    # 1. Створюємо схему raw, якщо її ще немає
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA};"))

    # 2. Extract з Data Lake -> Load у DWH (Full Load)
    tables = read_data_lake(data_lake_dir, regenerate)
    existing = set(inspect(engine).get_table_names(schema=RAW_SCHEMA))
    with engine.begin() as conn:                      # одна транзакція на все завантаження
        for name, df in tables.items():
            print(f"Завантаження {RAW_SCHEMA}.{name} ({len(df)} рядків)...")
            if name in existing:
                conn.execute(text(f"TRUNCATE TABLE {RAW_SCHEMA}.{name}"))
                mode = "append"
            else:
                mode = "replace"
            df.to_sql(name, conn, schema=RAW_SCHEMA, if_exists=mode,
                      index=False, chunksize=1000, method="multi")

    # 3. Контроль: кількість рядків у DWH
    print("\nПеревірка кількості рядків у DWH:")
    with engine.connect() as conn:
        for name in TABLES:
            cnt = conn.execute(text(f"SELECT COUNT(*) FROM {RAW_SCHEMA}.{name}")).scalar()
            print(f"  {RAW_SCHEMA}.{name:<14} {cnt:>6}")

    print(f"\nДані успішно завантажені у схему '{RAW_SCHEMA}'!")


if __name__ == "__main__":
    load_data_to_dwh()
