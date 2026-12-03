"""Reference of the upload format for the UI page «Формат загрузки» and API clients."""
from __future__ import annotations

from typing import Any

from .schemas import FORMAT, MAX_PRODUCTS_PER_IMPORT, ImportIn, ProductIn

EXAMPLE: dict[str, Any] = {
    "format": FORMAT,
    "source": "Мониторинг внешних полок, 01.12.2026",
    "as_of": "2026-12-01",
    "mode": "upsert",
    "products": [
        {
            "isin": "RU000A103Q99",
            "issuer_group": "ВТБ",
            "issuer": "Банк ВТБ (ПАО)",
            "series": "Б-1-235",
            "status": "outstanding",
            "dates": {"placement": "2026-11-11", "maturity": "2027-11-10",
                      "book_period": "с 10:00 30.10.2026 до 18:30 06.11.2026 (мск)"},
            "tenor_years": 1,
            "classification": {
                "product_type": "fixed_income_wrapper",
                "subtype": "фиксированный доход при погашении",
                "mechanics": "Фиксированный доход + участие выше 200%",
            },
            "underlying": {
                "asset_class": "ru_equity_single",
                "description": "Обыкновенная акция ПАО «Газпром», MOEX (TQBR, цена закрытия)",
                "items": [{"code": "GAZP", "isin": "RU0007661625"}],
            },
            "protection": {"type": "full", "level_pct": 100},
            "investor_access": "retail",
            "income": {
                "description": "фиксированный дополнительный доход 13,7% годовых при погашении; "
                               "переменный доход 1% * max(Относительная цена - 200%; 0%)",
                "target_yield_pa": 13.7,
                "coupon_frequency": "в конце срока",
                "autocall": False,
            },
            "terms": {"coupon_pa": 13.7, "participation_pct": 1, "strike_pct": 200},
            "scenarios": {"moderate_pa": 13.7, "method": "simple"},
            "risk_rating": 3,
            "pricing": {"issue_price_pct": 100, "nominal": 1000, "currency": "RUB", "min_investment": 10000},
            "volume": {"placed_quantity": 77813},
            "legal_form": "bond_structured_income",
            "texts": {
                "description": "Облигация Банка ВТБ на 1 год, привязанная к акции Газпрома…",
                "key_risks": "кредитный риск Банка ВТБ; ликвидность на вторичном рынке",
            },
            "links": [
                {"kind": "moex", "url": "https://www.moex.com/ru/bonds/ru000a103q99"},
            ],
            "tags": ["газпром"],
        }
    ],
}

RULES = [
    "Файл — JSON в кодировке UTF-8; поле format = \"spm.products.v1\".",
    f"В одной загрузке до {MAX_PRODUCTS_PER_IMPORT} карточек. Каждая проверяется отдельно: ошибка в одной не отменяет остальные.",
    "Ключ выпуска (key) по умолчанию — ISIN, а если его нет — «группа|серия». По ключу, ISIN или паре группа+серия "
    "загрузка находит уже сохранённую карточку.",
    "mode = upsert: карточка заменяется целиком (заметки аналитика и метки сохраняются, если их нет в файле); "
    "mode = merge: обновляются только переданные поля — удобно, чтобы, например, поменять статус или добавить объём размещения.",
    "Проценты — в процентах: 13.7 означает 13,7% (не 0.137). Даты — ГГГГ-ММ-ДД.",
    "Классификаторы принимают код или русское название (например, product_type: \"coupon_autocall\" или "
    "\"Купонные продукты на актив (автоколлы, барьерные и фиксированные купоны)\").",
    "Неизвестные поля отклоняются — свои атрибуты кладите в объект extra.",
    "Сначала можно сделать проверку без записи (preview): она покажет, что будет создано, изменено и где ошибки.",
]


def format_payload() -> dict[str, Any]:
    return {
        "format": FORMAT,
        "rules": RULES,
        "example": EXAMPLE,
        "envelope_schema": ImportIn.model_json_schema(),
        "product_schema": ProductIn.model_json_schema(),
    }
