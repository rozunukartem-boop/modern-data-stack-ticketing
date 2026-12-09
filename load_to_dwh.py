"""
load_to_dwh.py — Load (L)
Завантажує сирі Parquet-файли з Data Lake у схему raw сховища PostgreSQL (Docker).

Дані вантажаться "як є" (as is) — без очищення. Завантаження ідемпотентне:
кожна таблиця повністю перезаписується (Full Load, if_exists='replace'),
тому скрипт можна безпечно запускати повторно.

Якщо папки data_lake/ ще немає — дані спочатку генеруються.
"""

import os

import pandas as pd
from sqlalchemy import create_engine, text

from data_generator import DATA_LAKE_DIR, generate_all, save_to_data_lake

# Рядок підключення (значення з docker-compose.yml). Можна перевизначити змінною середовища.
DB_URL = os.getenv("DWH_URL", "postgresql+psycopg2://admin:adminpassword@localhost:5432/ticketing_dwh")
RAW_SCHEMA = "raw"

TABLES = ["venues", "events", "fans", "ticket_sales", "refunds", "reviews"]


def read_data_lake():
    """Читає raw_*.parquet з Data Lake. Генерує їх, якщо файлів немає."""
    missing = [t for t in TABLES
               if not os.path.exists(os.path.join(DATA_LAKE_DIR, f"raw_{t}.parquet"))]
    if missing:
        print(f"У Data Lake немає файлів для: {', '.join(missing)} — генеруємо...")
        save_to_data_lake(generate_all())

    return {t: pd.read_parquet(os.path.join(DATA_LAKE_DIR, f"raw_{t}.parquet")) for t in TABLES}


def load_data_to_dwh():
    engine = create_engine(DB_URL)

    # 1. Створюємо схему raw, якщо її ще немає
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA};"))

    # 2. Extract з Data Lake -> Load у DWH (Full Load)
    tables = read_data_lake()
    for name, df in tables.items():
        print(f"Завантаження {RAW_SCHEMA}.{name} ({len(df)} рядків)...")
        df.to_sql(name, engine, schema=RAW_SCHEMA, if_exists="replace",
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
