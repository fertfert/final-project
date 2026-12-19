# Бронирование переговорок

Асинхронный HTTP API для поиска комнат, просмотра свободных интервалов и управления собственными бронями. Администратор создаёт переговорки и указывает доступное оборудование.

## Локальный запуск

Нужны Docker с Compose v2 и свободные порты 8000 и 9000. Из корня репозитория выполните

```sh
docker compose up --build -d --wait
curl http://localhost:8000/api/v1/health
```

Ожидается `{"status":"ok"}`. При старте API выполняется `alembic upgrade head`, включая создание учебных пользователей. Данные PostgreSQL сохраняются в именованном томе. Остановить сервисы можно командой `docker compose down`.

[Контракт OpenAPI](openapi.yaml) · [Интерактивная документация](http://localhost:8000/docs) · [Решения](DECISIONS.md) · [План](docs/superpowers/plans/2026-12-19-booking.md)

Для запуска с заглушкой файл .env не нужен. Настройки можно переопределить в .env по образцу .env.example. POSTGRES_PASSWORD задайте до первой инициализации тома. Значения по умолчанию и демонстрационные пароли подходят только для локальной проверки. Для реального календаря укажите CALENDAR_BASE_URL=https://isdayoff.ru и пересоздайте API. Перед тестами верните http://calendar:9000.

## Первый запрос

У сотрудников alice и bob и администратора admin пароль образован из логина и суффикса `-secret`. Получить токен на сутки и создать комнату можно так (нужен jq)

```sh
API=http://localhost:8000/api/v1
TOKEN=$(curl -fsS "$API/auth/token" -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin-secret"}' | jq -r .access_token)
curl -fsS "$API/resources" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"name":"Волга","capacity":8}'
```

Для POST /bookings передайте resource_id, starts_at и ends_at с часовым поясом и заголовок Idempotency-Key с новым UUID. При сетевом сбое повторите тот же запрос с прежним ключом. В течение 15 минут подтвердите бронь через POST /bookings/{booking_id}/confirm. Отмена через POST /bookings/{booking_id}/cancel освобождает интервал.

## Оборудование

1. Администратор создаёт тип через POST /equipment с телом `{"name":"Проектор"}`. Список доступен через GET /equipment.
2. Для привязки отправляет POST /resources/{resource_id}/equipment с телом `{"equipment_id":1}`, подставив полученный идентификатор. Повторная привязка возвращает 409.
3. Сотрудник фильтрует комнаты через GET /resources?equipment_id=1 и проверяет время через GET /resources/{resource_id}/availability?date=YYYY-MM-DD.
4. Администратор удаляет связь через DELETE /resources/{resource_id}/equipment/{equipment_id}. Тип остаётся в справочнике.

## Проверка

На хосте с Python 3.12 при запущенном Compose выполните

```sh
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements-starter.txt openapi-spec-validator
openapi-spec-validator openapi.yaml
pytest tests/acceptance -q
pytest -q
```

Последняя команда включает приёмочные тесты. Запускайте последовательно на локальной базе, поскольку тесты создают данные и временно меняют режим заглушки. Для других портов задайте BASE_URL (с /api/v1) и CALENDAR_STUB_URL. Для диагностики используйте `docker compose logs api` и `docker compose exec api alembic current`.
