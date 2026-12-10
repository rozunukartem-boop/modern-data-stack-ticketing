"""
ticketing_pipeline.py — DAG Apache Airflow для квиткового оператора (варіант 17).

Конвеєр ELT:
    extract_and_load_raw_data  (PythonOperator) — генерація даних → Data Lake → схема raw   (ЛР №1)
    dbt_run_transformations    (BashOperator)   — dbt run: staging + marts                  (ЛР №2)
    dbt_test_quality_gate      (BashOperator)   — dbt test: Data Quality Gate               (ЛР №3)
"""

import os
import sys
from datetime import datetime, timedelta

try:  # Apache Airflow 3.x
    from airflow.sdk import DAG
    from airflow.providers.standard.operators.bash import BashOperator
    from airflow.providers.standard.operators.python import PythonOperator
except ImportError:  # Apache Airflow 2.x
    from airflow import DAG
    from airflow.operators.bash import BashOperator
    from airflow.operators.python import PythonOperator

# ------------------------------------------------------------------
# Шляхи (обчислюються відносно цього файлу — без жорстко прописаних шляхів)
#   <проєкт>/airflow/dags/ticketing_pipeline.py
# ------------------------------------------------------------------
DAGS_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(DAGS_DIR, "scripts")
PROJECT_DIR = os.path.abspath(os.path.join(DAGS_DIR, "..", ".."))

# Data Lake можна винести в іншу папку змінною середовища DATA_LAKE_DIR
# (у WSL краще у файлову систему Linux: читання Parquet з /mnt/c буває пошкодженим)
DATA_LAKE_DIR = os.getenv("DATA_LAKE_DIR", os.path.join(PROJECT_DIR, "data_lake"))
DBT_PROJECT_DIR = os.path.join(PROJECT_DIR, "ticketing_dbt")
DBT_PROFILES_DIR = DBT_PROJECT_DIR          # profiles.yml лежить у папці dbt-проєкту

# dbt беремо з того ж віртуального середовища, що й Airflow
_dbt_in_venv = os.path.join(os.path.dirname(sys.executable), "dbt")
DBT_BIN = _dbt_in_venv if os.path.exists(_dbt_in_venv) else "dbt"
DBT_ARGS = f'--project-dir "{DBT_PROJECT_DIR}" --profiles-dir "{DBT_PROFILES_DIR}"'


def extract_and_load():
    """Task 1: E + L. Генерує свіжі дані у Data Lake та завантажує їх у схему raw."""
    sys.path.insert(0, SCRIPTS_DIR)
    from load_to_dwh import load_data_to_dwh  # імпорт усередині задачі — DAG парситься швидко

    load_data_to_dwh(data_lake_dir=DATA_LAKE_DIR, regenerate=True)


# Базові налаштування для всіх задач DAG-а
default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,                          # кількість повторних спроб у разі помилки
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="ticketing_elt_pipeline",
    description="ELT-конвеєр квиткового оператора: raw → dbt run → dbt test",
    default_args=default_args,
    start_date=datetime(2026, 1, 1),
    schedule="@daily",                     # запуск щодня опівночі
    catchup=False,                         # не запускати за минулі дати
    tags=["ticketing", "elt", "dbt"],
) as dag:

    # Task 1: Видобуток та завантаження «сирих» даних (ЛР №1)
    extract_load_task = PythonOperator(
        task_id="extract_and_load_raw_data",
        python_callable=extract_and_load,
    )

    # Task 2: Трансформації dbt (ЛР №2)
    dbt_run_task = BashOperator(
        task_id="dbt_run_transformations",
        bash_command=f'"{DBT_BIN}" run {DBT_ARGS}',
    )

    # Task 3: Data Quality Gate — тести dbt (ЛР №3)
    dbt_test_task = BashOperator(
        task_id="dbt_test_quality_gate",
        bash_command=f'"{DBT_BIN}" test {DBT_ARGS}',
    )

    # Послідовність: тести запускаються лише після успішної трансформації
    extract_load_task >> dbt_run_task >> dbt_test_task
