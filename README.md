# BionicPRO · Спринт 9

## Запуск

Выполните `docker compose up -d --build`. При первом запуске Keycloak импортирует [тестовые учётные записи](keycloak/realm-export.json) в пустую БД. Дождитесь успешного выполнения `prosthesis_reports` в [Airflow](http://localhost:8081) (`admin` / `admin`) и откройте [приложение](http://localhost:3000).

## 1.1. Единый вход

[Диаграмма C4 для draw.io](schemas/C4_container.drawio.xml)

В каждой стране Keycloak подключается к местному каталогу или внешнему IdP. Персональные и медицинские данные остаются в стране представительства. BFF хранит токены на сервере и передаёт приложению идентификатор сессии.

![Диграмма C4 png](schemas/C4_container.png)

## 1.2. Вход с PKCE

React обращается к [Keycloak](http://localhost:8080) напрямую. В DevTools → Network включите Keep log и войдите под `user1` с паролем `password123`. В запросе `auth` проверьте `code_challenge` и `code_challenge_method=S256`, в `token` → Payload — `code_verifier`.

## 2.1. Архитектура отчётов

[Диаграмма C4 для draw.io](schemas/C4_container_reports.drawio.xml)

![Диаграмма C4 png](schemas/C4_container_reports.png)

## 2.2. Загрузка в ClickHouse

[Airflow DAG](airflow/dags/prosthesis_reports.py) ежедневно в 00:00 UTC объединяет данные CRM и телеметрию по ID протеза за предыдущие сутки. На стенде [CSV](airflow/data) имитируют выгрузку CRM, а [тестовые события](airflow/sql/sources.sql) привязаны к дате создания базы.

Проверить витрину можно командой

```bash
docker compose exec clickhouse clickhouse-client --user reports --password reports -d reports --query "SELECT report_date, client_id, prosthesis_id, movement_count, avg_response_ms FROM report_mart ORDER BY report_date, client_id, prosthesis_id"
```

## 2.3–2.4. API и доступ

[API](http://localhost:8000/docs) возвращает всю обработанную историю по `GET /reports` или выбранные дни по `GET /reports?from=2026-12-23&to=2026-12-26`. [Сервис](backend/auth.py) проверяет роль `prothetic_user` и определяет владельца по `iss` и `sub` токена Keycloak. Без токена API вернёт 401, для `user1` — 403.

## 2.5. Проверка отчёта

Войдите под `prothetic1` или `prothetic2` с паролем `prothetic123`. Нажмите **Получить отчёт**, затем **Скачать CSV**. Первый пилот видит только BP-101 и BP-102, второй — BP-201.

Пропущенные дни перечислены в `missing_dates`, а частичный файл помечен `_partial`. Если ни один день не обработан, API вернёт 409. За обработанный день без движений в CSV останутся только заголовки.
