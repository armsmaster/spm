"""Reference of the upload format for the UI page «Формат загрузки» and API clients."""
from __future__ import annotations

from typing import Any

from .schemas import FORMAT, MAX_FUNDS_PER_IMPORT, FundIn, ImportIn

EXAMPLE: dict[str, Any] = {
    "format": FORMAT,
    "source": "Монитор ОПИФ от 1 млрд, срез 30.11.2026",
    "as_of": "2026-11-30",
    "mode": "upsert",
    "funds": [
        {
            "investfunds_id": 4995,
            "name": "Первая – Накопительный",
            "management_company": "Первая",
            "fund_type": "open",
            "classification": {
                "asset_class": "money_market",
                "specialization": "Не определено",
                "geography": "Россия",
                "strategy": "Активная, денежный рынок: депозиты, короткие облигации и флоатеры, репо",
                "management_style": "active",
            },
            "payouts": {"policy": "none", "description": "нет"},
            "fees": {"management_pct": 1.0, "infrastructure_pct": 0.08, "other_pct": 0.25, "ter_pct": 1.33},
            "snapshot": {"as_of": "2026-11-30", "nav_mln": 563530.86, "nav_rank": 2},
            "periods": {
                "2026-Q3": {"nav_end_mln": 520352.94, "flow_mln": 22650.38, "return_unit_pct": 3.29,
                            "return_total_pct": 3.29},
                "2025": {"return_unit_pct": 21.21, "return_total_pct": 21.21, "flow_mln": 251986.99},
                "2026": {"start": "2025-12-30", "end": "2026-11-30", "return_unit_pct": 14.23, "payouts_pct": 0,
                         "return_total_pct": 14.23, "flow_mln": 177329.41, "profit_mln": 59510.23,
                         "nav_end_mln": 563530.86},
                "12M": {"start": "2025-11-30", "end": "2026-11-30", "return_unit_pct": 15.8, "payouts_pct": 0,
                        "return_total_pct": 15.8, "flow_mln": 200562.21, "profit_mln": 63788.93,
                        "nav_end_mln": 563530.86},
            },
            "links": [
                {"kind": "uk_page", "url": "https://first-am.ru/individuals/fund/pif-nakopitelniy"},
                {"kind": "investfunds", "url": "https://investfunds.ru/funds/4995/"},
            ],
            "quality": {
                "uk_link_status": "confirmed",
                "sources": "СЧА, притоки, доходность пая, комиссии – рэнкинги investfunds",
                "gaps": "презентации на сайте УК не найдено",
            },
        }
    ],
}

# a payout of «БКС Капитал» (investfunds.ru/funds/8710/), as in the monitor of 30.11.2026
PAYOUT_EXAMPLE: dict[str, Any] = {
    "2026-09-30": {"period": "3 кв. 2026", "amount_per_unit": 18.31, "pct_of_price": 3.91, "units_mln": 3.67,
                   "amount_mln": 67.13, "source": "investfunds", "source_url": "https://investfunds.ru/funds/8710/",
                   "status": "подтверждено"},
}

RULES = [
    "Файл – JSON в кодировке UTF-8; поле format = \"pfm.funds.v1\", фонды – в списке funds.",
    f"В одной загрузке до {MAX_FUNDS_PER_IMPORT} карточек. Каждая проверяется отдельно: ошибка в одной не отменяет остальные.",
    "Ключ фонда (key) по умолчанию – investfunds:<номер фонда на investfunds.ru>, если номера нет – reg:<номер правил>, "
    "иначе «УК|название». По ключу, номеру investfunds, номеру правил, ISIN или паре УК + название (без учёта регистра, "
    "«ё», тире и кавычек) загрузка находит уже сохранённую карточку.",
    "При прямой загрузке через API без mode применяется upsert. Для добавления периода передайте mode = merge. "
    "Перед заменой проверьте items[].removed_periods в ответе /imports/preview.",
    "mode = upsert: карточка заменяется целиком (заметки аналитика и метки сохраняются, если их нет в файле); "
    "mode = merge: обновляются только переданные поля – так удобно добавить новый квартал (periods) или выплату "
    "(distributions), не трогая остальное.",
    "Проценты – в процентах: 14.23 означает 14,23% (не 0.1423). Деньги – в млн руб. (поля с окончанием _mln). "
    "Комиссии и TER – % в год. Даты – ГГГГ-ММ-ДД.",
    "Показатели по периодам – в объекте periods, ключ – код периода: 2024-Q1 (квартал), 2025 (календарный год; текущий "
    "год – с начала года, укажите start и end), 2026-11 (месяц), 12M, 36M (скользящие периоды до даты среза), SI (с начала "
    "работы). Для каждого периода: СЧА на начало и конец, приток, доходность пая, выплаты в % и млн руб., доходность с "
    "учётом выплат, прибыль.",
    "Доходность с учётом выплат указывайте явно. Если у фонда нет выплат (payouts.policy = none), сайт считает её равной "
    "доходности пая; если выплаты есть, но не найдены, оставьте поле пустым.",
    "Выплаты дохода – в объекте distributions, ключ – дата фиксации реестра (ГГГГ-ММ-ДД).",
    "Классификаторы принимают код или русское название (например, asset_class: \"bonds\" или \"Облигации\").",
    "Неизвестные поля отклоняются – свои атрибуты кладите в объект extra.",
    "Сначала можно сделать проверку без записи (preview): она покажет, что будет создано, изменено и где ошибки.",
]


def format_payload() -> dict[str, Any]:
    return {
        "format": FORMAT,
        "rules": RULES,
        "example": EXAMPLE,
        "payout_example": PAYOUT_EXAMPLE,
        "envelope_schema": ImportIn.model_json_schema(),
        "fund_schema": FundIn.model_json_schema(),
    }
