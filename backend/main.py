import os
from datetime import date, timedelta
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from auth import ISSUER, current_subject

app = FastAPI(title="BionicPRO — отчёты")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET"],
    allow_headers=["Authorization"],
)


class ReportRow(BaseModel):
    report_date: date
    prosthesis_id: str
    movement_count: int
    avg_response_ms: float


class Report(BaseModel):
    period_from: date
    period_to: date
    missing_dates: list[date]
    rows: list[ReportRow]


def query(sql, **params):
    settings = {
        "database": "reports",
        "readonly": 1,
        "wait_end_of_query": 1,
        **{f"param_{name}": str(value) for name, value in params.items()},
    }
    try:
        response = httpx.post(
            os.environ["CLICKHOUSE_URL"],
            auth=(os.environ["CLICKHOUSE_USER"], os.environ["CLICKHOUSE_PASSWORD"]),
            params=settings,
            content=sql + " FORMAT JSON",
            timeout=10,
        )
        response.raise_for_status()
        return response.json()["data"]
    
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Витрина отчётов временно недоступна") from exc


def report_period(
    request: Request,
    start: str | None = Query(None, alias="from"),
    end: str | None = Query(None, alias="to"),
) -> tuple[date, date] | None:
    if not request.query_params:
        return None
    
    if not start or not end or len(request.query_params.multi_items()) != 2:
        raise HTTPException(400, "Укажите только from и to или запросите всю историю без параметров")
    
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        if first.isoformat() != start or last.isoformat() != end:
            raise ValueError
    except ValueError as exc:
        raise HTTPException(400, "Введите даты в формате ГГГГ-ММ-ДД") from exc
    
    if first > last:
        raise HTTPException(400, "Дата начала позже даты окончания")
    
    if first < date(1970, 1, 1) or last > date(2149, 6, 6):
        raise HTTPException(400, "Дата вне диапазона витрины")
    
    return first, last


@app.get("/reports")
def reports(
    response: Response,
    subject: UUID = Depends(current_subject),
    period: tuple[date, date] | None = Depends(report_period),
) -> Report:
    response.headers["Cache-Control"] = "no-store"
    ready = {
        date.fromisoformat(row["report_date"])
        for row in query("SELECT report_date FROM ready_days")
    }
    if not ready:
        raise HTTPException(409, "Первая загрузка Airflow ещё не завершена")

    owner = {"issuer": ISSUER, "subject": subject}
    clients = query(
        "SELECT client_id FROM clients WHERE issuer = {issuer:String} AND subject = {subject:UUID}",
        **owner,
    )
    if len(clients) != 1:
        raise HTTPException(403, "Учётная запись не привязана к клиенту CRM")

    start, end = period or (min(ready), max(ready))
    available = {day for day in ready if start <= day <= end}
    if not available:
        raise HTTPException(409, "В выбранном периоде нет обработанных дней. Выберите другой период.")
    
    days = (start + timedelta(days=n) for n in range((end - start).days + 1))
    missing = [day for day in days if day not in available]

    first, last = min(available), max(available)
    rows = query(
        """
        SELECT report_date, prosthesis_id, movement_count, avg_response_ms
        FROM report_mart
        WHERE issuer = {issuer:String} AND subject = {subject:UUID}
          AND client_id = {client_id:UInt32}
          AND report_date BETWEEN {start:Date} AND {end:Date}
        ORDER BY report_date, prosthesis_id
        """,
        **owner, client_id=clients[0]["client_id"], start=first, end=last,
    )
    return Report(period_from=first, period_to=last, missing_dates=missing, rows=rows)
