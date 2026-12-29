# Структурные продукты — API и токены доступа

Все функции интерфейса доступны через REST API за тем же адресом, что и UI:
`<SPM_PUBLIC_URL>/api/catalog/...` (каталог выпусков) и `<SPM_PUBLIC_URL>/api/admin/...` (платформа).
Интерактивная документация OpenAPI: `/api/catalog/docs`, `/api/admin/docs`.
Страница «Структурные продукты → Формат и API» в UI показывает те же сведения с примерами для curl и Python.

## Токены доступа

Для скриптов и интеграций используйте **персональные токены**:
меню пользователя → «Токены доступа (API)» → «Новый токен». Выберите «Структурные продукты» (`domain=catalog`).

Токен действует только в своём направлении, включая чтение данных и работу с фоновыми задачами.
Токены без указанного направления и токены прежних версий относятся к `catalog`.
Право `write` доступно администратору и операторам, которым разрешено менять данные этого направления.
Сокращение доступа переводит затронутые токены в режим чтения. Для второго раздела нужен отдельный токен.
См. также [API фондов](funds/api.md).

| Область (`scope`) | Что разрешено | Кому доступно |
|---|---|---|
| `read`  | чтение каталога, дашборда, справочников, истории загрузок, документов | всем ролям |
| `write` | всё из `read` + загрузка выпусков, документов и оценок, изменение цветов эмитентов | оператор, администратор |

- Токен показывается **один раз** при создании; в базе хранится только SHA-256.
- Срок действия — 1–730 дней (по умолчанию 90) или бессрочно. Активных токенов у пользователя — до 20.
- Права токена не выше прав владельца: при понижении роли токены `write` урезаются до `read`, при блокировке пользователя все его токены отзываются.
- Создавать и отзывать токены можно только из сеанса в браузере (не токеном). Администратор видит и может отозвать токены всех пользователей.
- Каждое действие через токен попадает в журнал действий с отметкой «через токен API».

Передавайте токен в заголовке:

```
Authorization: Bearer spm_pat_XXXXXXXXXXXXXXXXXXXXXXXX
```

## Каталог: основные запросы

| Метод и путь | Назначение | Роль |
|---|---|---|
| `GET /api/catalog/products` | список выпусков; фильтры `q`, `issuer_group`, `product_type`, `asset_class`, `underlying`, `status`, `protection_type`, `placed_from`/`placed_to`, `isin` и др.; `sort`, `order`, `limit` (≤1000), `offset` | viewer |
| `GET /api/catalog/products/facets` | значения фильтров с количеством выпусков | viewer |
| `GET /api/catalog/products/export.xlsx` | выгрузка в Excel с теми же фильтрами | viewer |
| `GET /api/catalog/products/{id}` | карточка: полный JSON, документы, оценки, похожие выпуски | viewer |
| `GET /api/catalog/products/{id}/revisions` | история изменений карточки | viewer |
| `GET /api/catalog/dashboard` | агрегаты для обзора рынка (те же фильтры) | viewer |
| `GET /api/catalog/underlyings` | базовые активы: число продуктов, эмитенты, доходности | viewer |
| `GET /api/catalog/reference` | справочники (виды продуктов, классы активов, статусы…) | viewer |
| `GET /api/catalog/organization-colors` | группы эмитентов за весь каталог, число выпусков и установленный цвет (`null` — авто) | viewer |
| `PATCH /api/catalog/organization-colors` | изменить указанные группы по `issuer_group`. Пример `{"changes":{"ВТБ":"#1456BC","Сбер":null}}` | operator |
| `GET /api/catalog/imports/format` | правила, пример и JSON Schema формата загрузки | viewer |
| `POST /api/catalog/imports/preview` | проверка загрузки без записи | operator |
| `POST /api/catalog/imports?wait=30` | загрузка выпусков (фоновая задача) | operator |
| `GET /api/catalog/imports`, `/imports/{id}` | история загрузок и результат по каждой карточке | viewer |
| `POST /api/catalog/imports/convert-excel` | Excel «Монитор внешних полок» → JSON загрузки | operator |
| `POST /api/catalog/products/{id}/documents` | прикрепить документ (multipart: `file`, `kind`, `title`, `source_url`) | operator |
| `GET /api/catalog/documents/{id}/download` | скачать документ | viewer |
| `POST /api/catalog/products/{id}/valuations` | добавить оценку справедливой стоимости (маржа эмитента) | operator |
| `PATCH /api/catalog/products/{id}/analyst` | заметки аналитика и метки | operator |

## Загрузка выпусков

`POST /api/catalog/imports` принимает JSON формата `spm.products.v1` (см. [import-format.md](import-format.md)),
ставит фоновую задачу и сразу отвечает `202 Accepted` с номером загрузки. С параметром `wait=N`
(до 60 секунд) сервер дождётся окончания обработки и ответит `200` с итогами; если не успел — `202`,
результат затем читается из `GET /api/catalog/imports/{id}`.

Статусы загрузки: `queued` → `running` → `succeeded` | `partial` (часть карточек с ошибками) | `failed`.

### curl

```bash
export SPM=http://localhost:8080 SPM_TOKEN=spm_pat_...

# проверка без записи
curl -s -X POST "$SPM/api/catalog/imports/preview" \
  -H "Authorization: Bearer $SPM_TOKEN" -H "Content-Type: application/json" \
  --data-binary @products.json

# загрузка с ожиданием результата
curl -s -X POST "$SPM/api/catalog/imports?wait=30" \
  -H "Authorization: Bearer $SPM_TOKEN" -H "Content-Type: application/json" \
  --data-binary @products.json

# выпуски Сбера с защитой капитала, свежие сверху
curl -s -G "$SPM/api/catalog/products" -H "Authorization: Bearer $SPM_TOKEN" \
  --data-urlencode "issuer_group=Сбер" --data-urlencode "protection_type=full" \
  --data-urlencode "sort=placement_date" --data-urlencode "order=desc"
```

### Python

```python
import json, os, urllib.request

SPM = os.environ.get("SPM_URL", "http://localhost:8080")
HEADERS = {"Authorization": f"Bearer {os.environ['SPM_TOKEN']}", "Content-Type": "application/json"}

def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(SPM + path, data=data, method=method, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)

envelope = json.load(open("products.json", encoding="utf-8"))
result = call("POST", "/api/catalog/imports?wait=30", envelope)
print(result["status"], result["created"], result["updated"], result["errors"])
```

### Документы из архива

`scripts/upload_documents.py` прикрепляет документы из архива «Документы по продуктам»
(папки `<эмитент>/<серия или ISIN>/…`) к карточкам; ссылки на первоисточники берёт из `Источники.md`.
Повторный запуск не создаёт дублей.

```bash
SPM_TOKEN=spm_pat_... python scripts/upload_documents.py "Документы по продуктам.zip" --url http://localhost:8080
```

## Ошибки

Ответы об ошибках — JSON `{"detail": "<текст по-русски>", ...}` с кодами `400/422` (неверные данные),
`401` (нет или истёк токен), `403` (не хватает роли или области токена), `404`, `409` (конфликт, например
документ уже прикреплён). Каждому запросу присваивается `X-Request-ID` — по нему запись находится в мониторе логов.
