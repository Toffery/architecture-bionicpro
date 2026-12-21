# BionicPRO · Спринт 9

## Задание 1.1. Единый вход и хранение учётных данных

[Исходник диаграммы C4 для draw.io (XML)](schemas/C4_container.drawio.xml)

В каждой стране развёрнут свой экземпляр Keycloak с подключением к местному каталогу или внешнему IdP. Персональные и медицинские данные хранятся в стране представительства.

BFF хранит access- и refresh-токены на сервере. Приложение получает только идентификатор сессии.

![Диаграмма контейнеров BionicPRO с единым входом](schemas/C4_container.png)

## Задание 1.2. Вход с PKCE

Проверка:

- `docker compose up -d --build` 
- в DevTools - Network включите Keep log до входа
- войдите на `http://localhost:3000` под `user1` с паролем `password123`

В запросе `auth` должны быть `code_challenge` и `code_challenge_method=S256`, в запросе `token` в `payload` - `code_verifier`. Запрос без PKCE `http://localhost:8080/realms/reports-realm/protocol/openid-connect/auth?client_id=reports-frontend&response_type=code&scope=openid&redirect_uri=http%3A%2F%2Flocalhost%3A3000%2F` должен вернуть `invalid_request` в адресе перенаправления.
