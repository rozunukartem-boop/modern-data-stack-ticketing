"""
data_generator.py — Extract (E)
Імітація OLTP-системи квиткового оператора (варіант 17).

Генерує 6 пов'язаних таблиць і зберігає їх у Data Lake (папка data_lake/)
у форматі Parquet:
    Виміри (Dimensions): venues, events, fans
    Факти  (Facts):      ticket_sales, refunds, reviews

Дані навмисно "брудні" (для очищення в ЛР №2):
    - ~10% fans.email = NULL
    - ~5% дублікатів у fans
    - ~20% reviews.comment = NULL
    - частина refunds.reason = NULL
"""

import os
import random
from datetime import datetime, timedelta

import pandas as pd
from faker import Faker

# ------------------------------------------------------------------
# Налаштування
# ------------------------------------------------------------------
SEED = 42
DATA_LAKE_DIR = os.getenv("DATA_LAKE_DIR", "data_lake")
NOW = datetime.now()   # момент генерації: продажі та повернення не можуть бути в майбутньому

N_VENUES = 25
N_EVENTS = 120
N_FANS = 1000
N_SALES = 5000
N_REVIEWS = 1500

fake = Faker("uk_UA")
Faker.seed(SEED)
random.seed(SEED)


# ==================================================================
# 1. ВИМІРИ (DIMENSIONS)
# ==================================================================

def generate_venues(num=N_VENUES):
    """Вимір: локації / стадіони."""
    venue_types = ["Стадіон", "Концертна зала", "Клуб", "Театр", "Палац спорту", "Open-air"]
    capacity_range = {
        "Стадіон": (15000, 70000),
        "Концертна зала": (800, 5000),
        "Клуб": (200, 1500),
        "Театр": (300, 1200),
        "Палац спорту": (3000, 12000),
        "Open-air": (2000, 30000),
    }
    venues = []
    for i in range(1, num + 1):
        v_type = random.choice(venue_types)
        venues.append({
            "venue_id": i,
            "venue_name": f"{v_type} «{fake.last_name()}»",
            "venue_type": v_type,
            "city": fake.city(),
            "address": fake.street_address(),
            "capacity": random.randint(*capacity_range[v_type]),
        })
    return pd.DataFrame(venues)


def generate_events(venues_df, num=N_EVENTS):
    """Вимір: події (концерти, матчі, вистави...). FK -> venues."""
    categories = {
        "Концерт": (400, 4000),
        "Футбол": (150, 1500),
        "Театр": (200, 1200),
        "Стендап": (300, 1500),
        "Фестиваль": (800, 5000),
        "Кіберспорт": (250, 2000),
    }
    venue_ids = venues_df["venue_id"].tolist()
    events = []
    for i in range(1, num + 1):
        category = random.choice(list(categories))
        low, high = categories[category]
        events.append({
            "event_id": i,
            "venue_id": random.choice(venue_ids),          # FK
            "event_name": f"{category}: {fake.catch_phrase()}",
            "category": category,
            "event_date": fake.date_time_between(start_date="-1y", end_date="+6M"),
            "base_price": round(random.uniform(low, high), 2),
        })
    return pd.DataFrame(events)


def generate_fans(num=N_FANS):
    """Вимір: користувачі (фанати). Містить навмисні NULL та дублікати."""
    fans = []
    for i in range(1, num + 1):
        email = fake.email() if random.random() > 0.1 else None   # ~10% NULL
        fans.append({
            "fan_id": i,
            "full_name": fake.name(),
            "email": email,
            "phone": fake.phone_number(),
            "city": fake.city(),
            "registration_date": fake.date_between(start_date="-2y", end_date="today"),
        })
    df = pd.DataFrame(fans)

    # ~5% дублікатів (будемо прибирати через ROW_NUMBER() у dbt, ЛР №2)
    duplicates = df.sample(frac=0.05, random_state=SEED)
    df = pd.concat([df, duplicates], ignore_index=True)
    return df


# ==================================================================
# 2. ФАКТИ (FACTS)
# ==================================================================

def generate_ticket_sales(fans_df, events_df, num=N_SALES):
    """Факт: продажі квитків. FK -> fans, events."""
    fan_ids = fans_df["fan_id"].drop_duplicates().tolist()
    events = events_df.set_index("event_id")
    event_ids = events.index.tolist()

    ticket_types = {"Standard": 1.0, "Fan Zone": 1.3, "VIP": 2.5, "Balcony": 0.8}
    sales = []
    for i in range(1, num + 1):
        event_id = random.choice(event_ids)
        ev = events.loc[event_id]
        ticket_type = random.choices(list(ticket_types), weights=[55, 20, 10, 15])[0]
        quantity = random.randint(1, 6)
        unit_price = round(ev["base_price"] * ticket_types[ticket_type], 2)

        # Квиток купують до дати події (від 0 до 120 днів раніше)
        sale_date = ev["event_date"] - timedelta(days=random.randint(0, 120),
                                                 minutes=random.randint(0, 1440))
        if sale_date > NOW:
            # Подія ще попереду -> квиток куплено раніше, ніж "зараз" (передпродаж)
            sale_date = NOW - (sale_date - NOW)
        sales.append({
            "sale_id": i,
            "fan_id": random.choice(fan_ids),               # FK
            "event_id": int(event_id),                       # FK
            "ticket_type": ticket_type,
            "quantity": quantity,
            "unit_price": unit_price,
            "total_amount": round(unit_price * quantity, 2),
            "payment_method": random.choice(["card", "apple_pay", "google_pay", "cash"]),
            "sale_date": sale_date,
            "status": random.choices(["completed", "refunded", "pending"], weights=[85, 8, 7])[0],
        })
    return pd.DataFrame(sales)


def generate_refunds(sales_df):
    """Факт: повернення квитків. Створюється для продажів зі статусом 'refunded'."""
    reasons = ["Подію скасовано", "Перенесення дати", "Особисті обставини",
               "Хвороба", "Помилкова покупка", "Подвійна оплата"]
    refunded = sales_df[sales_df["status"] == "refunded"]
    refunds = []
    for i, row in enumerate(refunded.itertuples(index=False), start=1):
        share = random.choice([1.0, 1.0, 0.9, 0.8, 0.5])       # повне або часткове
        refund_date = row.sale_date + timedelta(days=random.randint(1, 30))
        if refund_date > NOW:
            refund_date = row.sale_date + (NOW - row.sale_date) / 2
        refunds.append({
            "refund_id": i,
            "sale_id": row.sale_id,                           # FK
            "fan_id": row.fan_id,                             # FK
            "event_id": row.event_id,                         # FK
            "refund_amount": round(row.total_amount * share, 2),
            "refund_date": refund_date,
            "reason": random.choice(reasons) if random.random() > 0.15 else None,  # ~15% NULL
        })
    return pd.DataFrame(refunds)


def generate_reviews(fans_df, events_df, num=N_REVIEWS):
    """
    Факт (завдання до ЛР №1): відгуки.
    review_id, event_id (аналог product_id у нашому варіанті), fan_id (аналог user_id),
    rating 1..5, comment — для ~20% записів NULL.
    """
    fan_ids = fans_df["fan_id"].drop_duplicates().tolist()
    event_ids = events_df["event_id"].tolist()
    reviews = []
    for i in range(1, num + 1):
        reviews.append({
            "review_id": i,
            "event_id": random.choice(event_ids),            # FK
            "fan_id": random.choice(fan_ids),                # FK
            "rating": random.randint(1, 5),
            "comment": fake.sentence(nb_words=10) if random.random() > 0.2 else None,  # 20% NULL
            "review_date": fake.date_time_between(start_date="-1y", end_date="now"),
        })
    return pd.DataFrame(reviews)


# ==================================================================
# 3. ОРКЕСТРАЦІЯ
# ==================================================================

def generate_all():
    """Генерує всі таблиці й повертає словник {назва_таблиці: DataFrame}."""
    global NOW
    # Скидаємо генератори на початку кожного запуску — результат завжди однаковий,
    # навіть якщо функцію викликають повторно в тому самому процесі (напр. retry в Airflow)
    Faker.seed(SEED)
    random.seed(SEED)
    NOW = datetime.now()

    print("Починаємо генерацію даних (варіант 17 — квитковий оператор)...")
    df_venues = generate_venues()
    df_events = generate_events(df_venues)
    df_fans = generate_fans()
    df_sales = generate_ticket_sales(df_fans, df_events)
    df_refunds = generate_refunds(df_sales)
    df_reviews = generate_reviews(df_fans, df_events)

    return {
        "venues": df_venues,
        "events": df_events,
        "fans": df_fans,
        "ticket_sales": df_sales,
        "refunds": df_refunds,
        "reviews": df_reviews,
    }


def save_to_data_lake(tables, folder=DATA_LAKE_DIR):
    """Зберігає кожну таблицю як raw_<назва>.parquet у Data Lake."""
    os.makedirs(folder, exist_ok=True)
    for name, df in tables.items():
        path = os.path.join(folder, f"raw_{name}.parquet")
        df.to_parquet(path, index=False)
        print(f"  {path:<35} {len(df):>6} рядків")


if __name__ == "__main__":
    tables = generate_all()
    print("Збереження у Data Lake (Parquet)...")
    save_to_data_lake(tables)
    print("Генерація завершена! Файли у папці /data_lake")
