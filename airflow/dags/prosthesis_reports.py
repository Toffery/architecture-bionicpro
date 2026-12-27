"""Суточная витрина BionicPRO. Все границы интервалов заданы в UTC."""
import csv
import json
import logging
import os
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pendulum
import psycopg2
import requests
from airflow import DAG
from airflow.operators.python import PythonOperator
from psycopg2.extras import execute_values

ROOT = Path(__file__).resolve().parents[1]


def clickhouse(query, data="", **params):
    response = requests.post(
        os.environ["CLICKHOUSE_URL"],
        auth=(os.environ["CLICKHOUSE_USER"], os.environ["CLICKHOUSE_PASSWORD"]),
        params={"database": "reports", "query": query, "wait_end_of_query": 1, **params},
        data=data.encode(),
        timeout=(5, 60),
    )
    response.raise_for_status()
    return response.text.strip()


def insert_rows(table, columns, rows):
    if rows:
        data = "\n".join(json.dumps(row) for row in rows)
        clickhouse(f"INSERT INTO {table} ({columns}) FORMAT JSONCompactEachRow", data)


def load_crm():
    """Имитация CRM"""
    tables = {
        "clients": "client_id,issuer,subject",
        "orders": "order_id,client_id",
        "prostheses": "prosthesis_id,order_id",
    }
    with psycopg2.connect(os.environ["SOURCE_DSN"]) as conn, conn.cursor() as cur:
        for table, columns in tables.items():
            with (ROOT / "data" / f"{table}.csv").open(encoding="utf-8") as file:
                reader = csv.reader(file)
                if next(reader) != columns.split(","):
                    raise ValueError(f"Неверные столбцы в {table}.csv")
                rows = list(reader)
            
            if not rows or len({row[0] for row in rows}) != len(rows):
                raise ValueError(f"В {table}.csv нет данных или повторяются ключи")
            
            key, *fields = columns.split(",")
            updates = ", ".join(f"{name} = EXCLUDED.{name}" for name in fields)
            execute_values(
                cur,
                f"INSERT INTO crm.{table} ({columns}) VALUES %s "
                f"ON CONFLICT ({key}) DO UPDATE SET {updates}",
                rows,
            )


def select_days(data_interval_start, data_interval_end):
    day = data_interval_start.date()
    if (
        data_interval_start.time() != time.min
        or data_interval_end != data_interval_start + timedelta(days=1)
        or data_interval_end > datetime.now(timezone.utc)
    ):
        raise ValueError("Можно обработать только завершённые сутки")
    
    with psycopg2.connect(os.environ["SOURCE_DSN"]) as conn, conn.cursor() as cur:
        cur.execute("SELECT (min(occurred_at) AT TIME ZONE 'UTC')::date FROM telemetry.events")
        first_day = cur.fetchone()[0] or day
    
    ready = set(clickhouse("SELECT report_date FROM ready_days").splitlines())
    days = []
    while first_day < day:
        if first_day.isoformat() not in ready:
            days.append(first_day.isoformat())
        first_day += timedelta(days=1)
    return days + [day.isoformat()]


def publish_day(day):
    start = datetime.combine(day, time.min, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    load_id = str(uuid4())
    with psycopg2.connect(os.environ["SOURCE_DSN"]) as conn, conn.cursor() as cur:
        conn.set_session(isolation_level="REPEATABLE READ", readonly=True)
        cur.execute("SELECT issuer, subject, client_id FROM crm.clients")
        clients = cur.fetchall()
        cur.execute(
            "SELECT count(*) FROM telemetry.events WHERE occurred_at >= %s AND occurred_at < %s",
            (start, end),
        )
        expected = cur.fetchone()[0]
        cur.execute((ROOT / "sql/aggregate.sql").read_text(), {"start": start, "end": end})
        rows = cur.fetchall()

    if any(client_id is None for _, _, client_id, *_ in rows):
        raise ValueError(f"За {day} есть события протезов без владельца в CRM")

    insert_rows(
        "client_snapshots", "load_id, issuer, subject, client_id",
        [(load_id, *client) for client in clients],
    )
    insert_rows(
        "daily_reports",
        "issuer, subject, client_id, prosthesis_id, movement_count, avg_response_ms, report_date, load_id",
        [(*row, day.isoformat(), load_id) for row in rows],
    )

    totals = clickhouse(
        "SELECT count(), sum(movement_count) FROM daily_reports "
        "WHERE report_date = {day:Date} AND load_id = {load:UUID}",
        param_day=day.isoformat(), param_load=load_id,
    )
    if tuple(map(int, totals.split())) != (len(rows), expected):
        raise ValueError(f"За {day} не совпадают итоги PostgreSQL и ClickHouse")
    
    insert_rows("publications", "report_date, load_id", [(day.isoformat(), load_id)])
    logging.info("Опубликовано за %s: %s строк, %s движений", day, len(rows), expected)


def build_mart(ti):
    for day in ti.xcom_pull(task_ids="select_days"):
        publish_day(date.fromisoformat(day))


with DAG(
    dag_id="prosthesis_reports",
    start_date=pendulum.datetime(2024, 12, 1, tz="UTC"),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    tags=["bionicpro"],
) as dag:
    crm = PythonOperator(task_id="load_crm", python_callable=load_crm)
    days = PythonOperator(task_id="select_days", python_callable=select_days)
    mart = PythonOperator(task_id="build_mart", python_callable=build_mart)
    crm >> days >> mart
