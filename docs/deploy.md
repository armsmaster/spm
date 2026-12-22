# Сборка, публикация и ветки

## Ветки

| Ветка | Содержимое | Для кого |
|---|---|---|
| `main` | весь исходный код, Dockerfile'ы, `docker-compose.yml` + `docker-compose.override.yml` (сборка) + `docker-compose.dev.yml` | разработка, сборка образов |
| `prod` | только файлы для запуска готовых образов: `docker-compose.yml`, `infra/`, `.env.example`, `scripts/gen-env.py`, `scripts/upload_documents.py`, `docs/api.md`, `docs/import-format.md`, `docs/funds/`, `README.md` (= `deploy/prod/README.md`) | установка на сервер |

`docker-compose.yml` ссылается только на образы `${SPM_IMAGE_PREFIX}/spm-<сервис>:${SPM_VERSION}`.
Инструкции сборки лежат в `docker-compose.override.yml`, который Compose подхватывает автоматически, —
поэтому в `main` команда `docker compose up -d --build` собирает всё локально, а в `prod` (где override нет)
тот же файл скачивает готовые образы. Ветка `prod` генерируется скриптом и руками не редактируется.

## Выпуск версии

1. Поднимите `SPM_VERSION` в `.env.example`, закоммитьте в `main`, поставьте тег:
   ```bash
   git tag v0.2.1 && git push origin main v0.2.1
   ```
2. Соберите и опубликуйте образы в Docker Hub (нужен `docker login`):
   ```powershell
   .\scripts\publish-images.ps1 0.2.1 docker.io/edwardgordin
   ```
   или `scripts/publish-images.sh 0.2.1 docker.io/edwardgordin`. Публикуются теги `0.2.1` и `latest` для
   `spm-admin`, `spm-catalog`, `spm-funds`, `spm-web-shell`, `spm-web-mfe-market`, `spm-web-mfe-funds`, `spm-web-mfe-data`, `spm-web-mfe-admin`.
   Сторонние образы (postgres, keycloak, nginx, elasticsearch, fluent-bit) берутся из официальных репозиториев.
3. Обновите ветку `prod` и опубликуйте её:
   ```bash
   python scripts/build-prod-branch.py --source v0.2.1 --image-prefix docker.io/edwardgordin
   git push origin prod
   ```
   Скрипт собирает дерево `prod` из указанного коммита `main` во временном индексе (рабочая копия не меняется)
   и добавляет один коммит поверх `prod`. В `.env.example` ветки подставляются `SPM_IMAGE_PREFIX` и `SPM_VERSION`,
   переменные сборки (`PIP_*`, `NPM_REGISTRY`) удаляются.
4. На сервере — `git pull`, `gen-env.py --update`, новый `SPM_VERSION` в `.env`, `docker compose pull && docker compose up -d`
   (подробно — README ветки `prod`).

## Добавление сервиса или микрофронтенда

- **Бэкенд-сервис** `foo`: `backend/services/foo` (по образцу `catalog`), образ в `docker-compose.yml` и сборка в override,
  `foo` в `BUSINESS_SERVICES` у `db-init` и `DB_PASSWORD_FOO` в `.env.example` (`gen-env.py --update` допишет его на серверах),
  `location /api/foo/` в `infra/gateway/nginx.conf.template`, имя образа — в `scripts/publish-images.*`.
- **Микрофронтенд** `mfe-foo`: `frontend/apps/mfe-foo` (по образцу `mfe-data`: `base: /mfe/foo/`, `exposes: ./Manifest`),
  `COPY apps/mfe-foo/package.json` в `frontend/Dockerfile`, сервис в compose, `location /mfe/foo/` в шлюзе и запись
  в `frontend/apps/shell/public/config.json` — оболочка подключит модуль и его пункты меню.

## Корпоративный контур

Сборка внутри контура: зеркала `DOCKERHUB_MIRROR`, `QUAY_MIRROR`, `PIP_INDEX_URL` (+ `PIP_TRUSTED_HOST`), `NPM_REGISTRY`
и при необходимости `HTTP(S)_PROXY`/`NO_PROXY` в `.env` — они передаются в сборку как build args.
Без сборки в контуре: образы публикуются в Docker Hub снаружи, а сервер берёт их через прокси-репозиторий Docker Hub
(`SPM_IMAGE_PREFIX=<зеркало>/edwardgordin`).
