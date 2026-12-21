"""Reference data of the fund catalog: codes and titles of every classifier used in the import format.

Codes are stable identifiers stored in the database and used by the API; titles are what users see.
In uploaded JSON a classifier may be given either by its code or by its Russian title (any case),
see ``resolve``. Period codes (quarters, calendar years, trailing periods) are described in ``periods``.
"""
from __future__ import annotations

import re

# ----------------------------------------------------------------- fund types
FUND_TYPES: dict[str, str] = {
    "open": "ОПИФ – открытый",
    "exchange": "БПИФ – биржевой",
    "interval": "ИПИФ – интервальный",
    "closed": "ЗПИФ – закрытый",
}
FUND_TYPE_SHORT: dict[str, str] = {"open": "ОПИФ", "exchange": "БПИФ", "interval": "ИПИФ", "closed": "ЗПИФ"}

# ----------------------------------------------------------------- asset classes («Объект инвестирования»)
ASSET_CLASSES: dict[str, str] = {
    "money_market": "Денежный рынок",
    "bonds": "Облигации",
    "equity": "Акции",
    "mixed": "Смешанный",
    "precious_metals": "Драгоценные металлы",
    "commodities": "Товарный рынок",
    "real_estate": "Недвижимость",
    "mortgage": "Ипотечный",
    "credit": "Кредитный",
    "private_equity": "Прямые инвестиции",
    "venture": "Венчурный",
    "fund_of_funds": "Фонд фондов",
    "hedge": "Хедж-фонд",
    "other": "Прочее",
    "undisclosed": "Не определено",
}
# what the class is about – for the «Методика» page and tooltips
ASSET_CLASS_NOTES: dict[str, str] = {
    "money_market": "Короткие инструменты: репо с центральным контрагентом, депозиты, облигации с коротким сроком и "
                    "флоатеры. Доходность близка к ключевой ставке, цена пая растёт почти каждый день.",
    "bonds": "Рублёвые и валютные облигации государства и компаний. Доходность зависит от ставок и кредитного риска "
             "эмитентов; при росте ставок цена пая может снижаться.",
    "equity": "Акции российских компаний (отраслевые, дивидендные, широкий рынок). Самый волатильный класс "
              "среди открытых фондов.",
    "mixed": "Акции и облигации в одном портфеле; доля классов задаётся декларацией и решением управляющего.",
    "precious_metals": "Золото и другие драгоценные металлы (биржевые контракты, обезличенные металлические счета). "
                       "Цена пая следует за ценой металла в рублях.",
    "commodities": "Биржевые товары и товарные контракты.",
    "real_estate": "Недвижимость и права на неё; обычно ЗПИФ, паи обращаются ограниченно.",
}
ASSET_CLASS_ORDER = list(ASSET_CLASSES)

# ----------------------------------------------------------------- fund status
STATUSES: dict[str, str] = {
    "active": "Действует",
    "forming": "Формируется",
    "terminating": "Прекращается",
    "terminated": "Прекращён",
}

INVESTOR_ACCESS: dict[str, str] = {
    "retail": "Неквалифицированные инвесторы",
    "qualified": "Только квалифицированные",
    "undisclosed": "Не указано",
}

MANAGEMENT_STYLES: dict[str, str] = {
    "active": "Активное управление",
    "passive": "Пассивное (индексное)",
    "undisclosed": "Не указано",
}

PAYOUT_POLICIES: dict[str, str] = {
    "none": "Без выплат",
    "monthly": "Ежемесячно",
    "quarterly": "Ежеквартально",
    "semiannual": "Раз в полгода",
    "annual": "Ежегодно",
    "irregular": "Нерегулярно",
    "undisclosed": "Не указано",
}

UK_LINK_STATUSES: dict[str, str] = {
    "confirmed": "Подтверждено",
    "unconfirmed": "Не подтверждено полностью",
}

LINK_KINDS: dict[str, str] = {
    "uk_page": "Страница фонда на сайте УК",
    "presentation": "Презентация / обзор",
    "documents": "Документы фонда",
    "kid": "КИД – ключевой информационный документ",
    "rules": "Правила доверительного управления",
    "disclosure": "Раскрытие информации",
    "investfunds": "Investfunds",
    "cbonds": "Cbonds",
    "moex": "Мосбиржа",
    "payouts_source": "Источник данных о выплатах",
    "other": "Другое",
}

DOCUMENT_KINDS: dict[str, str] = {
    "kid": "КИД",
    "rules": "Правила ДУ",
    "presentation": "Презентация",
    "report": "Отчёт / обзор",
    "disclosure": "Раскрытие информации",
    "payouts": "Выплаты дохода",
    "other": "Другое",
}

CURRENCIES: dict[str, str] = {"RUB": "Рубль", "USD": "Доллар США", "EUR": "Евро", "CNY": "Юань"}

CLASSIFIERS: dict[str, dict[str, str]] = {
    "fund_type": FUND_TYPES,
    "asset_class": ASSET_CLASSES,
    "status": STATUSES,
    "investor_access": INVESTOR_ACCESS,
    "management_style": MANAGEMENT_STYLES,
    "payout_policy": PAYOUT_POLICIES,
    "uk_link_status": UK_LINK_STATUSES,
    "link_kind": LINK_KINDS,
    "document_kind": DOCUMENT_KINDS,
    "currency": CURRENCIES,
}

# Russian spellings met in rankings, fund rules and analysts' tables (lower case).
_ALIASES: dict[str, dict[str, str]] = {
    "fund_type": {
        "опиф": "open", "открытый": "open", "открытый пиф": "open", "открытый паевой инвестиционный фонд": "open",
        "бпиф": "exchange", "биржевой": "exchange", "биржевой пиф": "exchange", "биржевой паевой инвестиционный фонд": "exchange",
        "ипиф": "interval", "интервальный": "interval", "интервальный пиф": "interval",
        "зпиф": "closed", "закрытый": "closed", "закрытый пиф": "closed",
    },
    "asset_class": {
        "денежный": "money_market", "денежного рынка": "money_market", "фонд денежного рынка": "money_market",
        "денежный рынок": "money_market", "рынка денежных инструментов": "money_market",
        "облигаций": "bonds", "облигационный": "bonds", "облигационные": "bonds",
        "акций": "equity", "акционный": "equity",
        "смешанных инвестиций": "mixed", "смешанные": "mixed", "смешанный": "mixed", "сбалансированный": "mixed",
        "драгметаллы": "precious_metals", "драгоценных металлов": "precious_metals", "драгоценные металлы": "precious_metals",
        "золото": "precious_metals",
        "товарного рынка": "commodities", "товарный": "commodities", "сырьевой": "commodities",
        "недвижимости": "real_estate", "рентный": "real_estate",
        "ипотечный": "mortgage", "кредитный": "credit",
        "прямых инвестиций": "private_equity", "венчурный": "venture", "фондов": "fund_of_funds",
        "хедж-фонд": "hedge", "хедж-фондов": "hedge", "особо рисковых (венчурных) инвестиций": "venture",
        "прочее": "other", "не определено": "undisclosed", "нет данных": "undisclosed",
    },
    "status": {
        "действующий": "active", "работает": "active", "открыт": "active",
        "формирование": "forming", "формируется": "forming",
        "в стадии прекращения": "terminating", "прекращается": "terminating",
        "прекращен": "terminated", "прекращён": "terminated", "закрыт": "terminated", "ликвидирован": "terminated",
    },
    "investor_access": {
        "неквалифицированные": "retail", "для всех": "retail", "все инвесторы": "retail",
        "неквалифицированные инвесторы": "retail",
        "квалифицированные": "qualified", "квалифицированные инвесторы": "qualified", "квал": "qualified",
        "для квалифицированных инвесторов": "qualified",
        "не указано": "undisclosed", "не раскрыто": "undisclosed",
    },
    "management_style": {
        "активная": "active", "активный": "active", "активное": "active",
        "пассивная": "passive", "пассивный": "passive", "индексная": "passive", "индексный": "passive",
        "индексное": "passive",
    },
    "payout_policy": {
        "нет": "none", "без выплат": "none", "не выплачивается": "none",
        "ежемесячно": "monthly", "ежемесячная": "monthly", "раз в месяц": "monthly",
        "ежеквартально": "quarterly", "ежеквартальная": "quarterly", "раз в квартал": "quarterly",
        "раз в полгода": "semiannual", "полугодовая": "semiannual",
        "ежегодно": "annual", "раз в год": "annual",
    },
    "uk_link_status": {
        "подтверждено": "confirmed", "да": "confirmed",
        "не подтверждено": "unconfirmed", "не подтверждено полностью": "unconfirmed", "нет": "unconfirmed",
    },
    "link_kind": {
        "сайт ук": "uk_page", "страница фонда": "uk_page", "презентация": "presentation", "обзор": "presentation",
        "документы": "documents", "кид": "kid", "правила": "rules", "правила ду": "rules", "раскрытие": "disclosure",
        "мосбиржа": "moex", "выплаты": "payouts_source",
    },
    "document_kind": {
        "ключевой информационный документ": "kid", "правила доверительного управления": "rules",
        "презентация": "presentation", "отчёт": "report", "отчет": "report", "обзор": "report",
        "раскрытие": "disclosure", "выплаты": "payouts",
    },
}


def resolve(classifier: str, value: str | None) -> str | None:
    """Code for a code or title (case-insensitive, «ё» = «е»); None if unknown."""
    if value is None:
        return None
    items = CLASSIFIERS[classifier]
    v = str(value).strip()
    if v in items:
        return v
    low = _fold(v)
    for code, title in items.items():
        if _fold(title) == low or code.lower() == low:
            return code
    if classifier == "fund_type":
        for code, short in FUND_TYPE_SHORT.items():
            if short.lower() == low:
                return code
    aliases = {_fold(k): c for k, c in _ALIASES.get(classifier, {}).items()}
    return aliases.get(low)


def _fold(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower().replace("ё", "е"))


def reference_payload() -> dict:
    """Everything the UI and API clients need to show and fill classifiers."""
    from . import periods

    def items(d: dict[str, str]) -> list[dict[str, str]]:
        return [{"code": c, "title": t} for c, t in d.items()]

    return {
        "fund_types": [{"code": c, "title": t, "short": FUND_TYPE_SHORT[c]} for c, t in FUND_TYPES.items()],
        "asset_classes": [
            {"code": c, "title": t, "note": ASSET_CLASS_NOTES.get(c)} for c, t in ASSET_CLASSES.items()
        ],
        "statuses": items(STATUSES),
        "investor_access": items(INVESTOR_ACCESS),
        "management_styles": items(MANAGEMENT_STYLES),
        "payout_policies": items(PAYOUT_POLICIES),
        "uk_link_statuses": items(UK_LINK_STATUSES),
        "link_kinds": items(LINK_KINDS),
        "document_kinds": items(DOCUMENT_KINDS),
        "currencies": items(CURRENCIES),
        "period_kinds": periods.KIND_TITLES,
        "methodology": METHODOLOGY,
    }


# ----------------------------------------------------------------- how to read the numbers
METHODOLOGY: list[dict[str, str]] = [
    {
        "term": "СЧА",
        "text": "Стоимость чистых активов фонда – сколько стоит всё имущество фонда за вычетом обязательств. "
                "В мониторе – в млн руб. на дату среза.",
    },
    {
        "term": "Доходность пая",
        "text": "Изменение расчётной стоимости пая за период: цена на конец / цена на начало − 1. У фондов с выплатой "
                "дохода в день фиксации реестра пай дешевеет на сумму выплаты, поэтому доходность пая у них "
                "занижена и может быть отрицательной при положительном доходе инвестора.",
    },
    {
        "term": "Доходность с учётом выплат",
        "text": "Доходность пая + выплаты на пай с датой фиксации в периоде / цена пая на начало периода "
                "(без реинвестирования). У фондов без выплат она равна доходности пая. Если выплаты за период не "
                "найдены, поле остаётся пустым – доходность пая в этом случае не заменяет её.",
    },
    {
        "term": "Приток / отток",
        "text": "Чистое привлечение средств: выдача паёв минус погашение, млн руб. Выплаты дохода в приток не входят.",
    },
    {
        "term": "Прибыль фонда",
        "text": "Результат управления в рублях: СЧА на конец − СЧА на начало − приток + выплаты пайщикам. "
                "Это расчёт, а не отчётность УК; выплаты в рублях – оценка (доход на пай × число паёв).",
    },
    {
        "term": "TER",
        "text": "Суммарные расходы фонда, % в год: вознаграждение УК + спецдепозитарий, регистратор и др. + прочие "
                "расходы. В мониторе – максимум по правилам доверительного управления; фактические расходы могут "
                "быть ниже.",
    },
    {
        "term": "Периоды",
        "text": "Квартал – с последней даты рэнкинга прошлого квартала по последнюю дату квартала. Год – календарный; "
                "текущий год показывается с начала года до даты среза. «12 мес.», «3 года» и т. п. – скользящие "
                "периоды до даты среза.",
    },
    {
        "term": "Средние значения",
        "text": "Средняя доходность по группе фондов – простое среднее по фондам с данными (не взвешено по СЧА), "
                "медиана – середина ряда. Годовые проценты не складываются: доходность за несколько периодов – "
                "произведение (1 + доходность) − 1.",
    },
]
