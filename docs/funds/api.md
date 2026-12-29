# Фонды — API и токены доступа

Все функции интерфейса доступны через REST API за тем же адресом, что и UI:
`<SPM_PUBLIC_URL>/api/funds/...` (каталог фондов) и `<SPM_PUBLIC_URL>/api/admin/...` (платформа).
Интерактивная документация OpenAPI: `/api/funds/docs`, `/api/admin/docs`.
Страница «Фонды → Формат и API» в UI показывает те же сведения с примерами для curl и Python.

## Токены доступа

Для скриптов и интеграций используйте **персональные токены**:
меню пользователя → «Токены доступа (API)» → «Новый токен». Выберите «Фонды» (`domain=funds`).

Токен действует только в своём направлении, включая чтение данных и работу с фоновыми задачами.
Токены без указанного направления и токены прежних версий относятся к `catalog`.
Право `write` доступно администратору и операторам, которым разрешено менять данные этого направления.
Сокращение доступа переводит затронутые токены в режим чтения. Для второго раздела нужен отдельный токен.
См. также [API структурных продуктов](../api.md).

| Область (`scope`) | Что разрешено | Кому доступно |
|---|---|---|
| `read`  | чтение каталога, обзора рынка, справочников, истории загрузок, документов, выгрузка Excel | всем ролям |
| `write` | всё из `read` + загрузка карточек фондов и документов, заметки аналитика, изменение цветов УК | оператор, администратор |

- Токен показывается **один раз** при создании; в базе хранится только SHA-256.
- Срок действия – 1–730 дней (по умолчанию 90) или бессрочно. Активных токенов у пользователя – до 20.
- Права токена не выше прав владельца: при понижении роли токены `write` урезаются до `read`, при блокировке пользователя все его токены отзываются.
- Создавать и отзывать токены можно только из сеанса в браузере (не токеном). Администратор видит и может отозвать токены всех пользователей.
- Каждое действие через токен попадает в журнал действий с отметкой «через токен API».

Передавайте токен в заголовке:

```
Authorization: Bearer spm_pat_XXXXXXXXXXXXXXXXXXXXXXXX
```

## Каталог фондов: основные запросы

Показатели «за период» выбираются параметром `period` – код периода из `GET /api/funds/periods`
(`12M`, `2026`, `2025`, `2026-Q3` …); без него – период по умолчанию (12 месяцев, если он есть в данных).

| Метод и путь | Назначение | Роль |
|---|---|---|
| `GET /api/funds/periods` | периоды, за которые есть показатели, и период по умолчанию | viewer |
| `GET /api/funds/funds` | список фондов с показателями за `period`; фильтры `q`, `management_company`, `fund_type`, `asset_class`, `status`, `investor_access`, `management_style`, `payout_policy`, `has_payouts`, `uk_link_status`, `tag`, `isin`, `nav_min`/`nav_max` (млн руб.), `ter_min`/`ter_max`, `fee_min`/`fee_max`, `has_documents`; `sort`, `order`, `limit` (≤1000), `offset`. Ответ содержит итоги выборки (`totals`) | viewer |
| `GET /api/funds/funds/facets` | значения фильтров с количеством фондов, диапазоны СЧА и TER, периоды | viewer |
| `GET /api/funds/funds/export.xlsx` | выгрузка в Excel с теми же фильтрами; без `periods` – все периоды (такой файл можно исправить и загрузить обратно), с `periods` – только выбранные | viewer |
| `GET /api/funds/funds/{id}?period=` | карточка: полный JSON, все периоды, выплаты, документы, место среди фондов класса, похожие фонды | viewer |
| `GET /api/funds/funds/{id}/revisions` | история изменений карточки | viewer |
| `GET /api/funds/dashboard` | агрегаты для обзора рынка (те же фильтры и `period`) | viewer |
| `GET /api/funds/companies` | управляющие компании: фонды, СЧА, притоки, доходность | viewer |
| `GET /api/funds/reference` | справочники (типы фондов, классы активов, политики выплат…) и методика | viewer |
| `GET /api/funds/organization-colors` | УК за весь каталог, число фондов и установленный цвет (`null` — авто) | viewer |
| `PATCH /api/funds/organization-colors` | изменить указанные УК по `management_company`. Пример `{"changes":{"Первая":"#21A038","БКС":null}}` | operator |
| `GET /api/funds/imports/format` | правила, пример и JSON Schema формата загрузки | viewer |
| `POST /api/funds/imports/preview` | проверка загрузки без записи | operator |
| `POST /api/funds/imports?wait=30` | загрузка карточек фондов (фоновая задача) | operator |
| `GET /api/funds/imports`, `/imports/{id}` | история загрузок и результат по каждой карточке | viewer |
| `POST /api/funds/imports/convert-excel` | Excel «Монитор ОПИФ» → JSON загрузки (без записи) | operator |
| `POST /api/funds/funds/{id}/documents` | прикрепить документ (multipart: `file`, `kind`, `title`, `source_url`) | operator |
| `GET /api/funds/documents/{id}/download` | скачать документ | viewer |
| `PATCH /api/funds/funds/{id}/analyst` | заметки аналитика и метки | operator |
| `DELETE /api/funds/funds/{id}`, `POST /api/funds/funds/{id}/restore` | удалить и восстановить фонд | operator |

Сортировка `sort`: `nav_mln` (по умолчанию), `name`, `management_company`, `asset_class`, `nav_rank`, `ter_pct`,
`management_fee_pct`, `updated_at`, `created_at` и показатели периода – `return_total_pct`, `return_unit_pct`,
`flow_mln`, `profit_mln`, `payouts_pct`, `payouts_mln`, `nav_end_mln`, `nav_start_mln`.

## Загрузка фондов

`POST /api/funds/imports` принимает JSON формата `pfm.funds.v1` (см. [import-format.md](import-format.md)),
ставит фоновую задачу и сразу отвечает `202 Accepted` с номером загрузки. С параметром `wait=N`
(до 60 секунд) сервер дождётся окончания обработки и ответит `200` с итогами; если не успел – `202`,
результат затем читается из `GET /api/funds/imports/{id}`.

Статусы загрузки: `queued` → `running` → `succeeded` | `partial` (часть карточек с ошибками) | `failed`.

### curl

```bash
export SPM=http://localhost:8080 SPM_TOKEN=spm_pat_...

# Excel «Монитор ОПИФ» → JSON загрузки
curl -s -X POST "$SPM/api/funds/imports/convert-excel" \
  -H "Authorization: Bearer $SPM_TOKEN" -F "file=@Монитор ОПИФ.xlsx" > converted.json
# в converted.json: {"envelope": {...}, "warnings": [...]}; envelope сохраните в funds.json

# проверка без записи
curl -s -X POST "$SPM/api/funds/imports/preview" \
  -H "Authorization: Bearer $SPM_TOKEN" -H "Content-Type: application/json" \
  --data-binary @funds.json

# загрузка с ожиданием результата
curl -s -X POST "$SPM/api/funds/imports?wait=30" \
  -H "Authorization: Bearer $SPM_TOKEN" -H "Content-Type: application/json" \
  --data-binary @funds.json

# облигационные фонды с выплатой дохода: показатели за 12 месяцев, лучшие сверху
curl -s -G "$SPM/api/funds/funds" -H "Authorization: Bearer $SPM_TOKEN" \
  --data-urlencode "asset_class=bonds" --data-urlencode "has_payouts=true" \
  --data-urlencode "period=12M" --data-urlencode "sort=return_total_pct" --data-urlencode "order=desc"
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

envelope = json.load(open("funds.json", encoding="utf-8"))
result = call("POST", "/api/funds/imports?wait=30", envelope)
print(result["status"], result["created"], result["updated"], result["errors"])

page = call("GET", "/api/funds/funds?period=2026&sort=flow_mln&order=desc&limit=10")
for f in page["items"]:
    print(f["name"], f["management_company"], f["period"]["flow_mln"])
```

## Ошибки

Ответы об ошибках – JSON `{"detail": "<текст по-русски>", ...}` с кодами `400/422` (неверные данные),
`401` (нет или истёк токен), `403` (не хватает роли или области токена), `404`, `409` (конфликт, например
документ уже прикреплён). Каждому запросу присваивается `X-Request-ID` – по нему запись находится в мониторе логов.
