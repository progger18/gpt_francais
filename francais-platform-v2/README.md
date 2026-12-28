# Francais Platform 0.2 — простой запускаемый MVP

Проект рассчитан на один VPS с **1 vCPU, 20 ГБ RAM и 80 ГБ SSD/NVMe**. Основной режим — один Uvicorn worker. Никакого Kubernetes и микросервисной архитектуры здесь нет.

## Что уже работает в MVP

- FastAPI + Jinja2 + HTMX frontend.
- PostgreSQL 16, SQLAlchemy 2.0 async, Alembic.
- Локальный dev-вход, отключаемый в production.
- Telegram Login через OIDC Authorization Code + PKCE (после настройки в BotFather).
- Telegram-бот aiogram 3: `/start`, `/add`, `/words`, `/review`.
- Общая БД для сайта и Telegram-бота.
- Личный словарь и карточки интервального повторения SM-2.
- Журнал повторений.
- Минимальный грамматический тренажёр с семью демонстрационными заданиями A1–C1.
- Redis + Taskiq worker для генерации озвучки через edge-tts.
- Docker Compose, Nginx-конфигурация, резервное копирование PostgreSQL.

Это **не готовый коммерческий курс A1–C1**: в репозитории есть только семь демонстрационных упражнений (по одному-два примера на отдельные темы). Полный контент курса, читалка со spaCy, расширенная аналитика, полноценный движок спряжений и перенос старой SQLite-базы — следующие итерации.

## 1. Что нужно на компьютере

- Docker Desktop с включённым WSL2 backend (Windows) или Docker Engine + Compose plugin (Linux).
- Git (необязательно).
- 80 ГБ SSD на VPS достаточно для первого запуска, но аудио и бэкапы нужно ограничивать по объёму.

## 2. Быстрый запуск локально

На Windows рекомендую выполнять команды внутри WSL2 и хранить проект в Linux-файловой системе (например, `~/projects`), а не в `/mnt/c`. В PowerShell архив можно распаковать через `Expand-Archive`, в WSL/Linux — через `unzip`. Далее команды приведены для WSL/Linux:

```bash
unzip francais-platform-v2.zip
cd francais-platform-v2
cp .env.example .env
```

Открой `.env`. Для локального режима оставь:

```env
APP_ENV=development
DEV_AUTH_ENABLED=true
COOKIE_SECURE=false
```

Установи свои пароли `POSTGRES_PASSWORD` и `REDIS_PASSWORD`. Они должны совпадать с паролями в `DATABASE_URL` и `REDIS_URL`.

Собери и запусти три основных сервиса:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

Миграция PostgreSQL выполняется автоматически при старте web-контейнера. Добавь демонстрационные упражнения:

```bash
docker compose exec web python -m scripts.seed
```

Открой:

- Сайт: http://localhost:8000
- Swagger: http://localhost:8000/docs
- JSON API: `/api/v1/vocabulary`, `/api/v1/grammar`, `/api/v1/reviews/{card_id}` (требуют действующую сессию)
- Healthcheck: http://localhost:8000/healthz

На странице входа нажми **«Войти в демо-режим»**. Этот вход предназначен только для локальной разработки.

Полезные команды:

```bash
docker compose ps
docker compose logs -f web
docker compose logs -f db
docker compose stats
docker compose down
```

Обычный `docker compose down` сохраняет данные в именованных volumes. Не используй `docker compose down -v`, если не хочешь удалить БД, Redis и медиа.

## 3. Включить Telegram-бота

1. Создай отдельного тестового бота через `@BotFather`.
2. Заполни `BOT_TOKEN` в `.env`.
3. Запусти профиль бота:

```bash
docker compose --profile bot up -d --build bot
```

В Telegram отправь боту `/start`.

Команды:

```text
/add bonjour | здравствуйте
/words
/review
```

**Не запускай одновременно старую и новую polling-версию с одним токеном.** Для проверки используй отдельного тестового бота, пока старый `Francais-bot` продолжает работать.

## 4. Включить генерацию аудио

Worker запускается отдельно и не обязателен для старта сайта:

```bash
docker compose --profile worker up -d --build worker
```

После этого новые слова, добавленные на сайте или в боте, могут ставить задачу озвучки в Redis.

## 5. Включить Telegram OIDC для входа на сайт

Нужно настроить Telegram Login в `@BotFather`:

1. Открой Login Widget / Telegram Login для своего бота.
2. Добавь разрешённый домен сайта и Redirect URI вида `https://example.com/auth/telegram/callback`.
3. Сохрани Client ID и Client Secret.
4. Укажи их в `.env`:

```env
APP_ENV=production
DEV_AUTH_ENABLED=false
COOKIE_SECURE=true
PUBLIC_BASE_URL=https://example.com
TELEGRAM_CLIENT_ID=...
TELEGRAM_CLIENT_SECRET=...
TELEGRAM_REDIRECT_URI=https://example.com/auth/telegram/callback
```

Новый Telegram Login использует OIDC Authorization Code Flow с PKCE. ID token проверяется по JWKS Telegram; сервер проверяет подпись, issuer, audience, срок действия и nonce. Не включай dev-login на публичном сервере.

Замени оба пароля БД и Redis на длинные случайные значения (например, сгенерированные `openssl rand -hex 24`) и синхронно обнови `DATABASE_URL` и `REDIS_URL`. Не отправляй `.env` в Git и не пересылай токены в чат.

## 6. Развёртывание на VPS

### 6.1. Рекомендуемая раскладка

```text
/opt/francais-platform/    исходный код и compose
/var/lib/docker/           Docker volumes (PostgreSQL, Redis, media)
/opt/backups/francais/     резервные копии (желательно отдельный диск/объектное хранилище)
```

Скопируй проект на VPS, создай `.env` и выставь production-параметры:

```env
APP_ENV=production
DEV_AUTH_ENABLED=false
COOKIE_SECURE=true
PUBLIC_BASE_URL=https://example.com
```

Установи и настрой секреты Telegram, БД и Redis. Не открывай наружу порты PostgreSQL 5432 и Redis 6379.

Запуск:

```bash
docker compose up -d --build
docker compose exec web python -m scripts.seed
```

Бот и worker включай только при необходимости:

```bash
docker compose --profile bot up -d --build bot
docker compose --profile worker up -d --build worker
```

### 6.2. Nginx на хосте

Перед настройкой проверь, не заняты ли порты 80 и 443 действующим VPN или другими службами: `sudo ss -tulpn | grep -E ':(80|443)\b'`. Не останавливай VPN ради Nginx; сначала выясни, какие адреса и порты он использует.

Установи Nginx и Certbot на VPS (вне Docker), например на Debian/Ubuntu: `sudo apt update && sudo apt install -y nginx certbot python3-certbot-nginx`. Затем скопируй `infra/nginx/francais.conf` в `/etc/nginx/sites-available/francais`, замени `example.com`, включи сайт:

```bash
sudo ln -s /etc/nginx/sites-available/francais /etc/nginx/sites-enabled/francais
sudo nginx -t
sudo systemctl reload nginx
```

Выпусти сертификат Let's Encrypt и включи HTTPS:

```bash
sudo certbot --nginx -d example.com -d www.example.com
```

После выпуска сертификата обязательно установи `PUBLIC_BASE_URL=https://example.com`, `TELEGRAM_REDIRECT_URI=https://example.com/auth/telegram/callback` и `COOKIE_SECURE=true`, затем пересоздай web-контейнер:

```bash
docker compose up -d --force-recreate web
```

Файл Nginx в репозитории — стартовый HTTP reverse proxy; HTTPS-блоки Certbot добавляет на сервере.

## 7. Ресурсы для 1 vCPU / 20 ГБ RAM / 80 ГБ SSD

- Web: один Uvicorn worker. Не ставь `--workers 4` на одном vCPU.
- Taskiq: один child worker и максимум одна асинхронная задача одновременно (`--workers 1 --max-async-tasks 1`). По умолчанию у Taskiq два процесса, поэтому ограничение задано явно.
- PostgreSQL: `shared_buffers=512MB`, `max_connections=30` — стартовые, не универсальные значения.
- Redis: memory cap 384 MB, `noeviction`, чтобы Redis не выбрасывал элементы очереди при заполнении. Следи за ошибками записи и памятью.
- Bot: отдельный процесс только когда нужен. Он в основном ждёт Telegram updates.
- Worker: один worker-процесс. Тяжёлый NLP пока не загружать в API.
- Docker volumes занимают диск. Следи за `/var/lib/docker`, размером базы, аудио и архивами.
- Не хранить единственную копию бэкапа на том же VPS.

Проверка:

```bash
free -h
df -h
docker compose stats
docker system df
```

80 ГБ — это не только база: оставляй место ОС, Docker images, WAL, медиа и обновлениям. Для MVP установи лимит на объём аудиофайлов и переноси старые копии бэкапов с VPS.

## 8. Резервное копирование

Вручную:

```bash
chmod +x scripts/backup_postgres.sh scripts/restore_postgres.sh
BACKUP_DIR=/opt/backups/francais ./scripts/backup_postgres.sh
```

Скрипт сохраняет custom-format dump и удаляет локальные копии старше 14 дней (можно изменить `RETENTION_DAYS`). Для восстановления:

```bash
./scripts/restore_postgres.sh backups/francais-YYYYMMDDTHHMMSSZ.dump
```

Для ежедневного запуска через systemd:

```bash
sudo mkdir -p /opt/backups/francais
sudo cp infra/systemd/francais-backup.service /etc/systemd/system/
sudo cp infra/systemd/francais-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now francais-backup.timer
systemctl list-timers francais-backup.timer
```

Проверь `WorkingDirectory` и `ExecStart` в service-файле и замени `/opt/francais-platform` на фактический путь. Отдельно организуй копирование архивов на другое хранилище.

## 9. Локальные тесты

Для тестов доменной логики:

```bash
python -m pip install -r requirements-dev.txt
pytest -q
```

Тесты SM-2 и нормализации не требуют запущенной БД.

## 10. Следующие шаги развития

1. Перенести существующую SQLite-базу бота после резервной копии и сверки записей.
2. Добавить отдельные таблицы для значений, переводов и примеров слов.
3. Реализовать полноценную читалку с французской лемматизацией spaCy как отдельную задачу worker.
4. Разработать движок спряжений с тестами для регулярных и неправильных глаголов.
5. Расширить курс контентом A1–C1 и редактором упражнений.
6. Добавить аналитику по дням, темам и ошибкам.

## Важные ограничения MVP

- Начальные grammar exercises — демонстрационный контент, не готовая методика подготовки к TCF/CEFR.
- SM-2 реализован как базовая версия. Пользовательский алгоритм и расписание ещё нужно проверить на реальном наборе карточек.
- Генерация аудио зависит от доступности edge-tts и внешнего сервиса Microsoft; хранимые MP3 занимают место.
- Существующая SQLite-БД не мигрируется автоматически. Не останавливай старого бота до отдельной проверенной миграции.
- Перед публичным production-запуском необходимо провести проверку безопасности, домена, TLS, OIDC credentials, бэкапов и firewall.
