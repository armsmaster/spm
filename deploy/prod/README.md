# Монитор инвестиционных продуктов — установка на сервер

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

Затем настройте реверс-прокси (раздел ниже), откройте `SPM_PUBLIC_URL` и войдите:
логин `SPM_BOOTSTRAP_ADMIN_USERNAME` (по умолчанию `admin`), пароль — `SPM_BOOTSTRAP_ADMIN_PASSWORD` из `.env`.
При первом входе система попросит сменить пароль.

### Важные настройки `.env`

| Переменная | Что задаёт |
|---|---|
| `SPM_PUBLIC_URL` | адрес, который пользователи вводят в браузере (`https://spm.bank.ru`). Шлюз отвечает **только** на запросы с этим именем хоста; из него же строятся ссылки-приглашения и издатель токенов Keycloak |
| `GATEWAY_PORT` | порт шлюза на `127.0.0.1`, куда ходит реверс-прокси; на машине с другими системами — свободный порт |
| `GATEWAY_BIND` | `127.0.0.1` (по умолчанию) — шлюз доступен только с этой машины; `0.0.0.0` — только если прокси нет |
| `SPM_IMAGE_PREFIX`, `SPM_VERSION` | откуда и какую версию образов брать: `docker.io/edwardgordin`, `0.2.2` |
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

### Реверс-прокси на этой же ВМ

Система рассчитана на работу за реверс-прокси, который принимает HTTPS на 443 и передаёт запросы шлюзу:

```
браузер ──https://spm.bank.ru──► реверс-прокси (TLS) ──► 127.0.0.1:GATEWAY_PORT ──► gateway ──► UI, API, Keycloak
```

- Порт шлюза опубликован только на `127.0.0.1`: напрямую из сети система недоступна.
- Шлюз отвечает только на запросы, у которых заголовок `Host` равен имени хоста из `SPM_PUBLIC_URL`.
  Обращение по IP, по другому имени или к `127.0.0.1` без нужного `Host` получает `421 Misdirected Request`.
  Сменили адрес — поменяйте `SPM_PUBLIC_URL` и выполните `docker compose up -d` (шлюз и Keycloak перечитают его).

Требования к прокси:

| Что | Зачем |
|---|---|
| адрес шлюза — `http://127.0.0.1:<GATEWAY_PORT>` (именно `127.0.0.1`, не `localhost`) | Docker публикует порт только на IPv4 |
| `Host` передаётся без изменений | по нему шлюз пускает запрос, Keycloak и приложение строят ссылки |
| `X-Forwarded-Proto: https`, `X-Forwarded-For` с адресом клиента | cookie сеанса получает флаг `Secure`, в логах и журнале — реальный адрес пользователя |
| тело запроса до 60 МБ, таймаут ответа не меньше 180 с | загрузка документов и пакетов выпусков с ожиданием результата |

В примерах ниже `SPM_PUBLIC_URL=https://spm.bank.ru` и `GATEWAY_PORT=8096`.

**Caddy** (сайт в общем конфиге прокси; TLS-сертификат Let's Encrypt Caddy получает сам):

```caddy
spm.bank.ru {
	request_body {
		max_size 60MB
	}
	reverse_proxy 127.0.0.1:8096 {
		transport http {
			read_timeout 180s
			write_timeout 180s
		}
	}
}
```

Caddy по умолчанию передаёт `Host` как есть и выставляет `X-Forwarded-Proto/For/Host`; `trusted_proxies` не включайте.

**nginx**:

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name spm.bank.ru;
    ssl_certificate     /etc/ssl/spm/fullchain.pem;
    ssl_certificate_key /etc/ssl/spm/privkey.pem;

    client_max_body_size 60m;
    location / {
        proxy_pass http://127.0.0.1:8096;
        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-For   $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header Upgrade           $http_upgrade;
        proxy_set_header Connection        "upgrade";
        proxy_read_timeout 180s;
        proxy_send_timeout 180s;
    }
}
```

Проверка с машины, мимо прокси:

```bash
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: spm.bank.ru' http://127.0.0.1:8096/   # 200
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8096/                           # 421
```

По желанию на прокси можно закрыть консоль Keycloak (`/auth/admin`) для всех адресов, кроме администраторских:
сервисы обращаются к Keycloak по внутренней сети и такое ограничение их не задевает.

## Первые шаги после установки

1. **Пользователи**: «Администрирование → Пользователи → Добавить». Система выдаст ссылку-приглашение
   (действует `INVITE_TTL_DAYS` дней) — отправьте её сотруднику; по ней он задаёт пароль и входит.
   Просмотр даёт доступ к обоим каталогам. Для оператора выберите доступ к редактированию СП, фондов
   или обоих направлений. Администратору доступны оба направления, управление пользователями и расписаниями.
2. **Данные**. В разделе «Структурные продукты» загружайте JSON `spm.products.v1` или Excel «Монитор внешних полок».
   В разделе «Фонды» загружайте JSON `pfm.funds.v1` или Excel «Монитор ОПИФ».
   См. [формат выпусков](docs/import-format.md) и [формат фондов](docs/funds/import-format.md).
3. **Документы** к выпускам — вручную в карточке или пакетно из архива:
   ```bash
   SPM_TOKEN=spm_pat_... python3 scripts/upload_documents.py "Документы по продуктам.zip" --url "$SPM_PUBLIC_URL"
   ```
4. **Автоматизация**: для [СП](docs/api.md) и [фондов](docs/funds/api.md) создайте отдельные токены.

## Обновление

### С 0.2.0 или 0.2.1 до 0.2.2

Версия 0.2.2 добавляет общую настройку цветов эмитентов и управляющих компаний.
Сервисы `catalog` и `funds` при запуске применяют миграцию `0002` каждый в своей схеме.
Каждая миграция создаёт таблицу `organization_colors`. Карточки и документы сохраняются.
Новых переменных окружения нет. Перед обновлением сохраните резервную копию БД и `.env`.
В каталоге установки на ветке `prod` выполните

```bash
git pull --ff-only &&
sed -i 's/^SPM_VERSION=.*/SPM_VERSION=0.2.2/' .env &&
grep -Fx 'SPM_VERSION=0.2.2' .env &&
docker compose config --quiet &&
docker compose pull && docker compose up -d
docker compose ps
docker compose exec -T catalog alembic current
docker compose exec -T funds alembic current
```

У обоих сервисов ожидается `0002 (head)`. Под учётной записью оператора откройте «Обзор рынка →
Цвета организаций». Проверьте список эмитентов и УК, выбор цвета и предпросмотр. Для проверки без записи
нажмите «Отменить». Сохранение разрешено только в направлениях с правом записи.

**Откат к предыдущей версии 0.2.x.** Перед откатом остановите запись и сделайте свежую копию БД.
Пока в `.env` указана версия 0.2.2, остановите `catalog`, `funds` и их воркеры. Для каждого сервиса,
дошедшего до `0002`, выполните `docker compose run --rm --no-deps <сервис> alembic downgrade 0001`
с именем `catalog` или `funds`. Это удалит настройки цветов соответствующего каталога.
Затем верните прежний `SPM_VERSION` в `.env` и выполните `docker compose pull && docker compose up -d`.
При сбое миграции проверьте текущую ревизию перед откатом каждого сервиса.

**Только при переходе с 0.2.0.** В выпуск входит исправление импорта Excel ОПИФ и БПИФ из 0.2.1.
Для повторной обработки заново выберите исходные книги по одной в разделе «Загрузка фондов».
Режим «Обновить только переданные поля» сохранит прежние периоды. Если загрузчик обнаружит конфликт
ключа и номера Investfunds, проверьте историю карточки. Обновление не разделяет ранее объединённые карточки автоматически.

### С 0.1.x

Перед обновлением с 0.1.x сделайте резервную копию БД, тома `spm_documents`, конфигурации и `.env`.
Используйте тот же проект Compose и существующий realm `spm`.

```bash
git pull                                   # новая версия docker-compose.yml и infra/
python3 scripts/gen-env.py --update        # добавит в .env переменные, появившиеся в новой версии
sed -i 's/^SPM_VERSION=.*/SPM_VERSION=0.2.2/' .env
# При работе с прокси добавьте funds,funds-worker,mfe-funds в существующий NO_PROXY в .env
docker compose config --quiet
docker compose pull && docker compose up -d
```

Скрипт добавит пароль `DB_PASSWORD_FUNDS`. При запуске `db-init` создаст схему и роль для ПИФ,
а сервис `admin` выполнит миграцию `0002`. Существующие токены и право записи прежних операторов
останутся в СП. Предоставьте операторам доступ к фондам через «Администрирование → Пользователи».
Каталог фондов создаётся пустым. Загрузите данные из файла отдельно.

Проверьте `docker compose ps`, оба каталога и историю загрузок. Для отката на 0.1.x верните
прежние файлы развёртывания, образы, конфигурацию и резервную копию БД и документов за тот же момент.
Обновление меняет схему прав, поэтому одной смены тега недостаточно.

## Резервное копирование

Данные хранятся в томах Docker: `spm_pg-data` (база: каталог, пользователи Keycloak, журнал, задачи),
`spm_documents` (документы выпусков), `spm_funds-documents` (документы ПИФ с 0.2.0), `spm_es-data` (логи, можно не копировать).

```bash
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > backups/spm-$(date +%F).dump
docker run --rm -v spm_documents:/data -v "$PWD/backups":/b alpine tar czf /b/documents-$(date +%F).tgz -C /data .
# С версии 0.2.0
docker run --rm -v spm_funds-documents:/data -v "$PWD/backups":/b alpine tar czf /b/funds-documents-$(date +%F).tgz -C /data .
```

Восстановление базы: `docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backups/spm-YYYY-MM-DD.dump`.

## Диагностика

- `docker compose ps` — состояние; `docker compose logs -f catalog catalog-worker funds funds-worker admin` — логи сервисов.
- В UI: «Администрирование → Логи» (поиск по сервису, уровню, `request_id`), «Фоновые задачи» (статус и ошибки задач),
  «Журнал действий» (кто и что изменил).
- Консоль Keycloak: `SPM_PUBLIC_URL/auth/admin`, логин `KC_BOOTSTRAP_ADMIN_USERNAME` / `KC_BOOTSTRAP_ADMIN_PASSWORD`.
- Браузер или прокси получает `421 Misdirected Request` — запрос пришёл не на хост из `SPM_PUBLIC_URL`: проверьте,
  что прокси передаёт исходный `Host`, а `SPM_PUBLIC_URL` совпадает с адресом в браузере.
- `keycloak-config` завершился с ошибкой — проверьте `KC_BOOTSTRAP_ADMIN_*` в `.env` (`docker compose logs keycloak-config`).

## Состав

| Сервис | Назначение |
|---|---|
| `gateway` | nginx: единая точка входа (UI, API, Keycloak) на `127.0.0.1:GATEWAY_PORT`, только для хоста из `SPM_PUBLIC_URL` |
| `shell`, `mfe-market`, `mfe-funds`, `mfe-data`, `mfe-admin` | интерфейс: оболочка и микрофронтенды (обзор рынка и каталог; загрузка и API; администрирование) |
| `funds`, `funds-worker` | каталог ПИФ, периоды, УК, загрузки, документы, фоновые задачи фондов |
| `catalog`, `catalog-worker` | каталог выпусков, загрузки, документы, оценки; фоновые задачи каталога |
| `admin`, `scheduler` | вход, пользователи и приглашения, токены, журнал действий, задачи и расписания, логи |
| `keycloak`, `keycloak-config` | учётные записи и роли (realm `spm`) |
| `postgres`, `db-init` | PostgreSQL 16: одна база, отдельная схема и роль на сервис |
| `elasticsearch`, `es-setup`, `fluent-bit` | сбор и хранение логов контейнеров |
