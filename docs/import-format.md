# Формат загрузки выпусков `spm.products.v1`

Для ПИФ используется [отдельный формат](funds/import-format.md). Храните выпуски и фонды в разных файлах.

Один файл (или тело `POST /api/catalog/imports`) — это «конверт» с метаданными и списком карточек.
Полная JSON Schema и актуальный пример: `GET /api/catalog/imports/format` и страница UI «Структурные продукты → Формат и API».

```json
{
  "format": "spm.products.v1",
  "source": "Мониторинг внешних полок, 01.12.2026",
  "as_of": "2026-12-01",
  "mode": "upsert",
  "products": [ { ...карточка... }, { ... } ]
}
```

| Поле конверта | Обязательно | Описание |
|---|---|---|
| `format` | да | всегда `spm.products.v1` |
| `source` | нет | откуда данные: «Мониторинг 01.12.2026», «скрипт парсинга сайта» |
| `as_of` | нет | дата среза, `ГГГГ-ММ-ДД` |
| `mode` | нет | `upsert` (по умолчанию) — карточка заменяется целиком; `merge` — обновляются только переданные поля |
| `products` | да | от 1 до 5000 карточек |

## Правила

- UTF-8; проценты — в процентах (`13.7` = 13,7%, не `0.137`); даты — `ГГГГ-ММ-ДД`.
- Каждая карточка проверяется отдельно: ошибка в одной не отменяет остальные (итог загрузки — `partial`).
- **Сопоставление с каталогом**: по `key` (по умолчанию ISIN, а без ISIN — `группа|серия`), затем по ISIN, затем по паре группа + серия.
  Повторная загрузка того же файла ничего не меняет («без изменений»).
- В режиме `upsert` заметки аналитика (`analyst`) и метки (`tags`), которые ведутся в UI, сохраняются, если в файле их нет.
- Режим `merge` удобен для точечных обновлений: например, `{"isin": "RU000A10F2R8", "issuer_group": "Сбер", "series": "…", "status": "redeemed"}`.
- Классификаторы принимают код или русское название (`"product_type": "coupon_autocall"` или полное название вида).
- Неизвестные поля отклоняются — собственные атрибуты кладите в объект `extra`.
- Каждое изменение карточки сохраняет новую ревизию (история и сравнение версий — вкладка «История» карточки).
- Перед записью можно выполнить проверку `POST /api/catalog/imports/preview`: она покажет, что будет создано, изменено и где ошибки.

## Карточка выпуска

Обязательные поля: `issuer_group`, `series`, `status`, `classification.product_type`, `underlying.asset_class`,
`protection.type`, `investor_access`.

| Блок | Поля |
|---|---|
| идентификация | `key`, `isin`, `issuer_group` (Сбер, ВТБ, АТОН, БКС…), `issuer` (юрлицо), `series`, `name` (маркетинговое название), `status` |
| `dates` | `placement`, `maturity`, `book_period` (текст); `tenor_years` — срок, лет (если не задан — по датам) |
| `classification` | `product_type`, `subtype`, `mechanics` (как конструкцию называет документ) |
| `underlying` | `asset_class`, `description`, `items[]`: `code` (SBER, IMOEX, USDRUB, CR:LKOH…), `name`, `kind`, `isin`, `weight_pct`, `note` |
| `protection` | `type`, `level_pct` (100 — полная; минимум выплаты для частичной; барьер для условной), `description` |
| `income` | `description`, `target_yield_pa` (ориентир, % годовых), `target_yield_text`, `coupon_frequency`, `autocall`, `autocall_description` |
| `terms` | `coupon_pa`, `guaranteed_coupon_pa`, `coupon_barrier_pct`, `memory`, `autocall_barrier_pct`, `knock_in_barrier_pct`, `participation_pct`, `cap_pct`, `strike_pct`, `observation_frequency`, `notes` |
| `scenarios` | `moderate_pa`, `positive_pa`, `negative_pa`, `stress_pa` (% годовых по паспорту), `method` (`simple`/`compound`), `horizon_years` |
| `risk_rating` | риск-рейтинг паспорта, 1–7 |
| `pricing` | `issue_price_pct`, `nominal`, `min_investment`, `currency` (RUB, USD, CNY…) и текстовые `*_text` |
| `volume` | `issue_amount`, `placed_amount`, `placed_quantity`, `note` |
| `legal_form` | юридическая форма (код) |
| `texts` | `description`, `investor_view`, `key_risks`, `costs`, `early_exit`, `legal_form` |
| `links[]` | `kind` (moex, issuer, passport, disclosure…), `title`, `url` |
| `quality` | `sources` (страницы документов для ключевых цифр), `discrepancies`, `gaps` |
| `analyst` | `score` (К1–К5), `comment` |
| `tags`, `extra` | метки; произвольные атрибуты |

Базовые активы распознаются и по тексту `underlying.description` (тикеры, ISIN, названия компаний и индексов),
поэтому `items` можно не перечислять — но явный список точнее.

## Классификаторы

### Вид продукта (`classification.product_type`)

| Код | Вид продукта |
|---|---|
| `fixed_income_wrapper` | Фиксированный доход в структурной обёртке |
| `protected_participation` | Защита капитала + участие в росте |
| `protected_binary` | Защита капитала + бинарный (сценарный) доход |
| `coupon_autocall` | Купонные продукты на актив (автоколлы, барьерные и фиксированные купоны) |
| `bond_index_strategy` | Индексные стратегии на облигации |
| `delta_one_foreign` | Иностранные активы через рубль (дельта-1) |
| `credit_linked` | Кредитные ноты |
| `leveraged_call` | Опционы с плечом (дисконт без защиты) |
| `unprotected_participation` | Участие в росте без защиты (с плечом) |
| `undisclosed` | Условия не раскрыты |

### Класс базового актива (`underlying.asset_class`)

`ru_equity_single` — акции РФ, одна бумага · `ru_equity_basket` — акции РФ, корзина · `ru_equity_index` — индекс акций РФ ·
`foreign` — иностранные активы и валюта · `bonds` — ОФЗ / облигации · `bond_indices` — индексы облигаций ·
`hybrid` — несколько классов · `credit` — кредитный риск · `fx` — валюта · `rates` — процентные ставки ·
`commodities` — товарные активы · `crypto` — криптовалюта (через ETF) · `undisclosed` — не раскрыто

### Прочие

- `status`: `planned` — плановое размещение · `placing` — идёт размещение · `outstanding` — в обращении ·
  `otc_active` — внебиржевое предложение · `redeemed` — погашен · `cancelled` — отменён.
  Фоновая задача ежедневно переводит выпуски с прошедшей датой погашения в `redeemed`, а начавшие размещение — в `placing`.
- `protection.type`: `full`, `partial`, `conditional` (барьер), `none`, `undisclosed`.
- `investor_access`: `qualified`, `retail`, `undisclosed`.
- `legal_form`: `structured_bond`, `bond_structured_income`, `otc_contract`, `other`.

## Загрузка из Excel

Таблица «Монитор внешних полок» (лист с карточками и лист «Файлы и источники») преобразуется в этот формат
автоматически: в UI достаточно выбрать `.xlsx` на странице «Загрузка», через API — `POST /api/catalog/imports/convert-excel`
(multipart, поле `file`), затем отправить полученный JSON в `/imports`. Замечания преобразования (нераспознанные значения)
возвращаются в `warnings`.
