# Монитор структурных продуктов — установка на сервер

Эта ветка (`prod`) содержит только то, что нужно для запуска **готовых образов** из Docker Hub:
`docker-compose.yml`, конфигурации инфраструктуры (`infra/`), шаблон `.env.example`, вспомогательные скрипты
и документацию по API. Исходный код и сборка — в ветке `main`.

## Требования

- Linux-сервер (или ВМ) с Docker Engine 24+ и плагином Docker Compose v2.20+.
- 4 ГБ ОЗУ (рекомендуется 6 ГБ), 2 vCPU, 20 ГБ диска под базу, документы и логи.
- Доступ к Docker Hub (`docker.io`) и `quay.io` — напрямую или через корпоративное зеркало.
- Python 3.9+ — только для `scripts/gen-env.py` (один раз) и `scripts/upload_documents.py`.

## Установка

```bash
git clone -b prod https://github.com/armsmaster/spm.git && cd spm
python3 scripts/gen-env.py          # создаёт .env со случайными паролями
nano .env                           # SPM_PUBLIC_URL, GATEWAY_PORT, зеркала (см. ниже)
docker compose pull
docker compose up -d
docker compose ps                   # все сервисы running/healthy через 1–2 минуты
```

Откройте `SPM_PUBLIC_URL` (по умолчанию `http://localhost:8080`) и войдите:
логин `SPM_BOOTSTRAP_ADMIN_USERNAME` (по умолчанию `admin`), пароль — `SPM_BOOTSTRAP_ADMIN_PASSWORD` из `.env`.
При первом входе система попросит сменить пароль.

### Важные настройки `.env`

| Переменная | Что задаёт |
|---|---|
| `SPM_PUBLIC_URL` | адрес, который пользователи вводят в браузере (`https://spm.bank.local`). Из него строятся ссылки-приглашения и издатель токенов Keycloak — должен совпадать с реальным адресом |
| `GATEWAY_PORT`, `GATEWAY_BIND` | порт и интерфейс шлюза; за обратным прокси с TLS — `GATEWAY_BIND=127.0.0.1` |
| `SPM_IMAGE_PREFIX`, `SPM_VERSION` | откуда и какую версию образов брать: `docker.io/edwardgordin`, `0.1.0` |
| `DOCKERHUB_MIRROR`, `QUAY_MIRROR` | зеркала реестров в корпоративном контуре |
| `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` | исходящий прокси для контейнеров (если нужен) |
| `FLUENTBIT_PORT` | порт приёма логов на `127.0.0.1`; поменяйте, если 24224 занят другой системой |
| `ES_JAVA_OPTS`, `LOG_RETENTION_DAYS` | память Elasticsearch и срок хранения логов |

Пароли (`*_PASSWORD`, `KC_BACKEND_CLIENT_SECRET`) сгенерированы автоматически; храните `.env` только на сервере.

### Корпоративный контур (зеркало Docker Hub)

```dotenv
DOCKERHUB_MIRROR=nexus.bank.local:8443/dockerhub
QUAY_MIRROR=nexus.bank.local:8443/quay
SPM_IMAGE_PREFIX=nexus.bank.local:8443/dockerhub/edwardgordin
```

### HTTPS

Шлюз слушает HTTP. TLS завершайте на корпоративном балансировщике или обратном прокси (nginx, Caddy),
передающем заголовки `X-Forwarded-Proto` и `X-Forwarded-Host`; в `.env` укажите `SPM_PUBLIC_URL=https://…`
и `GATEWAY_BIND=127.0.0.1`.

## Первые шаги после установки

1. **Пользователи**: «Администрирование → Пользователи → Добавить». Система выдаст ссылку-приглашение
   (действует `INVITE_TTL_DAYS` дней) — отправьте её сотруднику; по ней он задаёт пароль и входит.
   Роли: **просмотр** (дашборд, каталог, документы), **оператор** (+ загрузка выпусков, документов, оценки),
   **администратор** (+ пользователи, журнал действий, логи, фоновые задачи и расписания).
2. **Данные**: «Данные → Загрузка» — JSON формата `spm.products.v1` или Excel «Монитор внешних полок»
   (описание — `docs/import-format.md`).
3. **Документы** к выпускам — вручную в карточке или пакетно из архива:
   ```bash
   SPM_TOKEN=spm_pat_... python3 scripts/upload_documents.py "Документы по продуктам.zip" --url "$SPM_PUBLIC_URL"
   ```
4. **Автоматизация**: персональные токены доступа и API — `docs/api.md`.

## Обновление

```bash
git pull                                   # новая версия docker-compose.yml и infra/
python3 scripts/gen-env.py --update        # добавит в .env переменные, появившиеся в новой версии
sed -i 's/^SPM_VERSION=.*/SPM_VERSION=0.2.0/' .env
docker compose pull && docker compose up -d
```

Миграции баз данных применяются автоматически при старте сервисов. Откат — прежнее значение `SPM_VERSION`
(если новая версия не меняла схему БД; иначе — восстановление из резервной копии).

## Резервное копирование

Данные хранятся в томах Docker: `spm_pg-data` (база: каталог, пользователи Keycloak, журнал, задачи),
`spm_documents` (файлы документов), `spm_es-data` (логи, можно не копировать).

```bash
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > backups/spm-$(date +%F).dump
docker run --rm -v spm_documents:/data -v "$PWD/backups":/b alpine tar czf /b/documents-$(date +%F).tgz -C /data .
```

Восстановление базы: `docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backups/spm-YYYY-MM-DD.dump`.

## Диагностика

- `docker compose ps` — состояние; `docker compose logs -f catalog catalog-worker admin` — логи сервисов.
- В UI: «Администрирование → Логи» (поиск по сервису, уровню, `request_id`), «Фоновые задачи» (статус и ошибки задач),
  «Журнал действий» (кто и что изменил).
- Консоль Keycloak: `SPM_PUBLIC_URL/auth/admin`, логин `KC_BOOTSTRAP_ADMIN_USERNAME` / `KC_BOOTSTRAP_ADMIN_PASSWORD`.
- `keycloak-config` завершился с ошибкой — проверьте `KC_BOOTSTRAP_ADMIN_*` в `.env` (`docker compose logs keycloak-config`).

## Состав

| Сервис | Назначение |
|---|---|
| `gateway` | nginx: единая точка входа (UI, API, Keycloak) |
| `shell`, `mfe-market`, `mfe-data`, `mfe-admin` | интерфейс: оболочка и микрофронтенды (обзор рынка и каталог; загрузка и API; администрирование) |
| `catalog`, `catalog-worker` | каталог выпусков, загрузки, документы, оценки; фоновые задачи каталога |
| `admin`, `scheduler` | вход, пользователи и приглашения, токены, журнал действий, задачи и расписания, логи |
| `keycloak`, `keycloak-config` | учётные записи и роли (realm `spm`) |
| `postgres`, `db-init` | PostgreSQL 16: одна база, отдельная схема и роль на сервис |
| `elasticsearch`, `es-setup`, `fluent-bit` | сбор и хранение логов контейнеров |
