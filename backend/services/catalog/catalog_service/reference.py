"""Reference data of the catalog: codes and titles of every classifier used in the import format.

Codes are stable identifiers stored in the database and used by the API; titles are what users see.
In uploaded JSON a classifier may be given either by its code or by its Russian title (any case),
see ``resolve``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# ----------------------------------------------------------------- product types (analyst classification)
PRODUCT_TYPES: list[dict] = [
    {
        "code": "fixed_income_wrapper", "num": 1,
        "title": "Фиксированный доход в структурной обёртке", "short": "Фикс. доход в обёртке",
        "description": "Доход фиксирован или привязан к ключевой ставке; структурная часть срабатывает только при росте "
                       "актива более чем в 2 раза",
        "identify": "Цена размещения ниже номинала или фиксированный «дополнительный доход»; условие по активу – рост выше "
                    "200%; у дисконтных и фиксированных выпусков все сценарии паспорта почти одинаковы; у выпусков на "
                    "ключевую ставку разброс задаёт ставка",
        "risks": "Кредитный риск эмитента; долгий срок (до 7 лет) и низкая ликвидность; структурная часть почти не влияет "
                 "на доход",
    },
    {
        "code": "protected_participation", "num": 2,
        "title": "Защита капитала + участие в росте", "short": "Защита + участие",
        "description": "100% номинала при погашении; доход – доля роста базового актива (часто с потолком)",
        "identify": "«Уровень защиты капитала 100%»; доход = коэффициент участия × рост актива, часто «min(…; X%)» – "
                    "потолок; негативный сценарий паспорта = 0%",
        "risks": "Нулевой доход, если актив не вырос; потолок дохода; кредитный риск эмитента",
    },
    {
        "code": "protected_binary", "num": 3,
        "title": "Защита капитала + бинарный (сценарный) доход", "short": "Защита + бинарный доход",
        "description": "100% номинала; фиксированная премия, если выполнено одно условие (рост выше барьера, один актив "
                       "обгоняет другой)",
        "identify": "Один барьер (105–120%) или сравнение двух активов; доход – фиксированный процент «если…, иначе 0»",
        "risks": "Нулевой доход при невыполнении условия; кредитный риск эмитента",
    },
    {
        "code": "coupon_autocall", "num": 4,
        "title": "Купонные продукты на актив (автоколлы, барьерные и фиксированные купоны)", "short": "Купонные / автоколлы",
        "description": "Регулярный купон – условный или фиксированный, часто с досрочным отзывом; возврат номинала зависит "
                       "от поведения актива (барьер) или защищён (отдельный подвид)",
        "identify": "«Купонный барьер», «барьер отзыва», «эффект памяти» или фиксированный купон; при погашении выплата "
                    "зависит от актива (доля худшего актива ниже «предельного значения») или защищена формулой",
        "risks": "Потеря части номинала при пробое барьера; доход ограничен купоном; досрочный отзыв обрывает доход",
    },
    {
        "code": "bond_index_strategy", "num": 5,
        "title": "Индексные стратегии на облигации", "short": "Индексные стратегии",
        "description": "Доход и погашение следуют индексу портфеля облигаций за вычетом вознаграждения; защиты нет",
        "identify": "Базовый актив – индексы (SBRBCPI2, SBERFBPI, SBERFBRI…); в формуле погашения «БАфин/БАнач − K×t/365»",
        "risks": "Погашение ниже номинала при падении индекса; вознаграждение за управление; зависимость от методики индекса",
    },
    {
        "code": "delta_one_foreign", "num": 6,
        "title": "Иностранные активы через рубль (дельта-1)", "short": "Дельта-1 на иностр. активы",
        "description": "Повторяет динамику иностранного индекса или ETF с пересчётом в рубли за вычетом вознаграждения; "
                       "защиты нет",
        "identify": "Иностранный ETF/индекс и курс USD/RUB в формуле; вознаграждение K в % годовых; купона нет",
        "risks": "Полный рыночный и валютный риск; вознаграждение K; риск инфраструктуры по иностранным активам",
    },
    {
        "code": "credit_linked", "num": 7,
        "title": "Кредитные ноты", "short": "Кредитные ноты",
        "description": "Повышенный доход за принятие кредитного риска третьего лица (компании или государства); при "
                       "кредитном событии – потеря",
        "identify": "«Контрольное лицо», «кредитное событие», «итоговая цена»; ориентир дохода выше ОФЗ",
        "risks": "Потеря большей части вложений при кредитном событии; доход не зависит от рынка, но ограничен",
    },
    {
        "code": "leveraged_call", "num": 8,
        "title": "Опционы с плечом (дисконт без защиты)", "short": "Опционы с плечом",
        "description": "Покупка по 10–22% номинала; доход – рост актива выше уровня, иначе потеря почти всей суммы",
        "identify": "Цена размещения 10–22% номинала; при погашении 0,01–0,02% номинала; доход только от роста актива",
        "risks": "Потеря почти всей суммы без роста актива; высокая волатильность",
    },
    {
        "code": "unprotected_participation", "num": 10,
        "title": "Участие в росте без защиты (с плечом)", "short": "Участие без защиты",
        "description": "Доход – рост актива с коэффициентом участия (часто больше 100%); при падении убыток повторяет "
                       "падение актива; защиты нет",
        "identify": "Коэффициент участия (125–445%) без «уровня защиты капитала»; при падении – выплата по формуле ниже "
                    "номинала; часто риск 7 из 7",
        "risks": "Убыток повторяет падение актива (или худшей акции); плечо усиливает и доход, и волатильность",
    },
    {
        "code": "undisclosed", "num": 9,
        "title": "Условия не раскрыты", "short": "Условия не раскрыты",
        "description": "Паспорта нет, есть только сообщения эмитента",
        "identify": "Нет паспорта – вид определить нельзя",
        "risks": "—",
    },
]

ASSET_CLASSES: dict[str, str] = {
    "ru_equity_single": "Акции РФ – одна бумага",
    "ru_equity_basket": "Акции РФ – корзина",
    "ru_equity_index": "Индекс акций РФ",
    "foreign": "Иностранные активы + валюта",
    "bonds": "ОФЗ / облигации",
    "bond_indices": "Индексы облигаций (стратегии)",
    "hybrid": "Гибрид (несколько классов)",
    "credit": "Кредитный риск",
    "fx": "Валюта",
    "rates": "Процентные ставки",
    "commodities": "Товарные активы",
    "crypto": "Криптовалюта (через ETF)",
    "undisclosed": "Не раскрыто",
}

STATUSES: dict[str, str] = {
    "planned": "Плановое размещение",
    "placing": "Идёт размещение",
    "outstanding": "В обращении",
    "otc_active": "Внебиржевое предложение",
    "redeemed": "Погашен",
    "cancelled": "Отменён",
}

PROTECTION_TYPES: dict[str, str] = {
    "full": "Полная (100%)",
    "partial": "Частичная",
    "conditional": "Условная (барьер)",
    "none": "Нет",
    "undisclosed": "Не раскрыто",
}

INVESTOR_ACCESS: dict[str, str] = {
    "qualified": "Квалифицированные",
    "retail": "Неквалифицированные",
    "undisclosed": "Не раскрыто",
}

LEGAL_FORMS: dict[str, str] = {
    "structured_bond": "Структурная облигация",
    "bond_structured_income": "Облигация со структурным доходом",
    "otc_contract": "Внебиржевой договор (ПФИ)",
    "other": "Другое",
}

YIELD_METHODS: dict[str, str] = {
    "simple": "Простой процент (прирост / срок)",
    "compound": "Сложный процент",
}

UNDERLYING_KINDS: dict[str, str] = {
    "equity": "Акция РФ",
    "equity_foreign": "Иностранная акция",
    "etf": "Фонд (ETF)",
    "index": "Индекс",
    "bond": "Облигация",
    "bond_index": "Индекс облигаций",
    "fx": "Валютная пара",
    "rate": "Процентная ставка",
    "commodity": "Товар",
    "credit": "Кредитный риск",
    "other": "Другое",
}

DOCUMENT_KINDS: dict[str, str] = {
    "passport": "Паспорт / КИД",
    "presentation": "Презентация / обзор",
    "key_terms": "Ключевые условия",
    "issue_decision": "Решение о выпуске",
    "placement_terms": "Условия размещения",
    "disclosure": "Сообщение эмитента",
    "other": "Другое",
}

CURRENCIES: dict[str, str] = {"RUB": "Рубль", "USD": "Доллар США", "CNY": "Юань", "EUR": "Евро", "CHF": "Франк"}

LINK_KINDS: dict[str, str] = {
    "issuer_page": "Страница продукта у эмитента",
    "passport_site": "Паспорт на сайте эмитента",
    "moex": "Мосбиржа",
    "disclosure": "Раскрытие эмитента",
    "other": "Ссылка",
}

PRODUCT_TYPE_TITLES = {t["code"]: t["title"] for t in PRODUCT_TYPES}
PRODUCT_TYPE_SHORT = {t["code"]: t["short"] for t in PRODUCT_TYPES}

CLASSIFIERS: dict[str, dict[str, str]] = {
    "product_type": PRODUCT_TYPE_TITLES,
    "asset_class": ASSET_CLASSES,
    "status": STATUSES,
    "protection_type": PROTECTION_TYPES,
    "investor_access": INVESTOR_ACCESS,
    "legal_form": LEGAL_FORMS,
    "yield_method": YIELD_METHODS,
    "underlying_kind": UNDERLYING_KINDS,
    "document_kind": DOCUMENT_KINDS,
    "link_kind": LINK_KINDS,
}

# extra spellings accepted in uploads (lower case)
_ALIASES: dict[str, dict[str, str]] = {
    "investor_access": {"квал": "qualified", "неквал": "retail", "квалифицированные инвесторы": "qualified",
                        "неквалифицированные инвесторы": "retail", "не раскрыто": "undisclosed"},
    "status": {"действующее внебиржевое предложение": "otc_active", "размещение завершено": "outstanding",
               "плановое размещение": "planned", "в обращении": "outstanding"},
    "protection_type": {"100%": "full", "полная": "full", "условная": "conditional", "частичная": "partial", "нет": "none"},
    "asset_class": {"индексы облигаций (стратегии сбера и др.)": "bond_indices", "ключевая ставка": "rates",
                    "не раскрыто": "undisclosed"},
}


def resolve(classifier: str, value: str | None) -> str | None:
    """Code for a code or title (case-insensitive); None if unknown."""
    if value is None:
        return None
    items = CLASSIFIERS[classifier]
    v = str(value).strip()
    if v in items:
        return v
    low = v.lower()
    for code, title in items.items():
        if title.lower() == low or code.lower() == low:
            return code
    if classifier == "product_type":
        for t in PRODUCT_TYPES:
            if t["short"].lower() == low or str(t["num"]) == low:
                return t["code"]
    return _ALIASES.get(classifier, {}).get(low)


def reference_payload() -> dict:
    """Everything the UI and API clients need to show and fill classifiers."""
    return {
        "product_types": PRODUCT_TYPES,
        "asset_classes": [{"code": c, "title": t} for c, t in ASSET_CLASSES.items()],
        "statuses": [{"code": c, "title": t} for c, t in STATUSES.items()],
        "protection_types": [{"code": c, "title": t} for c, t in PROTECTION_TYPES.items()],
        "investor_access": [{"code": c, "title": t} for c, t in INVESTOR_ACCESS.items()],
        "legal_forms": [{"code": c, "title": t} for c, t in LEGAL_FORMS.items()],
        "yield_methods": [{"code": c, "title": t} for c, t in YIELD_METHODS.items()],
        "underlying_kinds": [{"code": c, "title": t} for c, t in UNDERLYING_KINDS.items()],
        "document_kinds": [{"code": c, "title": t} for c, t in DOCUMENT_KINDS.items()],
        "link_kinds": [{"code": c, "title": t} for c, t in LINK_KINDS.items()],
        "currencies": [{"code": c, "title": t} for c, t in CURRENCIES.items()],
    }


# ----------------------------------------------------------------- known underlyings
@dataclass(frozen=True)
class Underlying:
    code: str
    name: str
    kind: str
    isin: str | None = None


_KNOWN: list[Underlying] = [
    # Russian equities
    Underlying("GAZP", "Газпром", "equity", "RU0007661625"),
    Underlying("LKOH", "ЛУКОЙЛ", "equity", "RU0009024277"),
    Underlying("SBER", "Сбербанк", "equity", "RU0009029540"),
    Underlying("WUSH", "ВУШ Холдинг", "equity", "RU000A105EX7"),
    Underlying("ALRS", "АЛРОСА", "equity", "RU0007252813"),
    Underlying("NVTK", "НОВАТЭК", "equity", "RU000A0DKVS5"),
    Underlying("YDEX", "Яндекс", "equity", "RU000A107T19"),
    Underlying("TRNFP", "Транснефть ап", "equity", "RU0009091573"),
    Underlying("MTSS", "МТС", "equity", "RU0007775219"),
    Underlying("DOMRF", "ДОМ.РФ", "equity", "RU000A0ZZFU5"),
    Underlying("ROSN", "Роснефть", "equity", "RU000A0J2Q06"),
    Underlying("SIBN", "Газпром нефть", "equity", "RU0009062467"),
    Underlying("TATN", "Татнефть", "equity", "RU0009033591"),
    Underlying("T", "Т-Технологии", "equity", "RU000A107UL4"),
    Underlying("X5", "ИКС 5 (X5)", "equity", "RU000A108X38"),
    Underlying("MOEX", "Московская Биржа", "equity", "RU000A0JR4A1"),
    Underlying("AFKS", "АФК Система", "equity", "RU000A0DQZE3"),
    Underlying("VTBR", "ВТБ", "equity", "RU000A0JP5V6"),
    Underlying("HYDR", "РусГидро", "equity", "RU000A0JPKH7"),
    Underlying("RASP", "Распадская", "equity", "RU000A0B90N8"),
    Underlying("AFLT", "Аэрофлот", "equity", "RU0009062285"),
    Underlying("HEAD", "Хэдхантер", "equity", "RU000A107662"),
    Underlying("OZON", "Озон", "equity", "RU000A10CW95"),
    Underlying("SVCB", "Совкомбанк", "equity", "RU000A0ZZAC4"),
    Underlying("SNGS", "Сургутнефтегаз", "equity", "RU0008926258"),
    Underlying("SNGSP", "Сургутнефтегаз ап", "equity", "RU0009029524"),
    Underlying("UPRO", "Юнипро", "equity", "RU000A0JNGA5"),
    Underlying("RUAL", "РУСАЛ", "equity", "RU000A1025V3"),
    Underlying("GMKN", "Норильский никель", "equity", "RU0007288411"),
    Underlying("PLZL", "Полюс", "equity", "RU000A0JNAA8"),
    Underlying("MGNT", "Магнит", "equity", "RU000A0JKQU8"),
    Underlying("CHMF", "Северсталь", "equity", "RU0009046510"),
    Underlying("NLMK", "НЛМК", "equity", "RU0009046452"),
    Underlying("PHOR", "ФосАгро", "equity", "RU000A0JRKT8"),
    # indices, bonds, bond indices
    Underlying("IMOEX", "Индекс МосБиржи", "index", "RU000A0JP7K5"),
    Underlying("RGBI", "Индекс гособлигаций RGBI", "index", "RU000A0JQV87"),
    Underlying("SU26248", "ОФЗ 26248", "bond", "RU000A108EH4"),
    Underlying("SU26230", "ОФЗ 26230", "bond", "RU000A100EF5"),
    Underlying("SU26249", "ОФЗ 26249", "bond", "RU000A10BVC8"),
    Underlying("SBRBCMI2", "Индекс денежной компоненты подборки облигаций 2 (Сбер)", "bond_index", "RU000A10DR83"),
    Underlying("SBRBCPI2", "Индекс подборки портфеля облигаций 2 (Сбер)", "bond_index", "RU000A10DR91"),
    Underlying("SBRFBMI", "Индекс денежной компоненты флоатеров (Сбер)", "bond_index", "RU000A10GES9"),
    Underlying("SBERFBPI", "Индекс портфеля флоатеров (Сбер)", "bond_index", "RU000A10GER1"),
    Underlying("SBERFBRI", "Индекс портфеля флоатеров с реинвестированием (Сбер)", "bond_index", "RU000A10GEQ3"),
    # foreign
    Underlying("IBIT", "iShares Bitcoin Trust ETF", "etf", "US46438F1012"),
    Underlying("MCHI", "iShares MSCI China ETF", "etf", "US46429B6719"),
    Underlying("URA", "Global X Uranium ETF", "etf", "US37954Y8710"),
    Underlying("IXYNTR", "S&P Consumer Discretionary Select Sector NTR", "index"),
    Underlying("IXCNTR", "S&P Communication Services Select Sector NTR", "index"),
    Underlying("BKNG", "Booking Holdings", "equity_foreign", "US09857L1089"),
    Underlying("AMZN", "Amazon", "equity_foreign", "US0231351067"),
    Underlying("PEP", "PepsiCo", "equity_foreign", "US7134481081"),
    Underlying("MCD", "McDonald's", "equity_foreign", "US5801351017"),
    Underlying("T.US", "AT&T", "equity_foreign", "US00206R1023"),
    Underlying("NFLX", "Netflix", "equity_foreign", "US64110L1061"),
    Underlying("GOOG", "Alphabet (класс C)", "equity_foreign", "US02079K1079"),
    Underlying("MSFT", "Microsoft", "equity_foreign", "US5949181045"),
    Underlying("ADBE", "Adobe", "equity_foreign", "US00724F1012"),
    Underlying("PG", "Procter & Gamble", "equity_foreign", "US7427181091"),
    Underlying("WMT", "Walmart", "equity_foreign", "US9311421039"),
    Underlying("MP", "MP Materials", "equity_foreign", "US5533681012"),
    Underlying("ALB", "Albemarle", "equity_foreign", "US0126531013"),
    Underlying("GAP", "Gap", "equity_foreign", "US3647601083"),
    Underlying("VALE", "Vale (АДР)", "equity_foreign", "US91912E1055"),
    Underlying("AA", "Alcoa", "equity_foreign", "US0138721065"),
    Underlying("CCL", "Carnival", "equity_foreign", "BMG2004J1036"),
    Underlying("GM", "General Motors", "equity_foreign", "US37045V1008"),
    Underlying("ORCL", "Oracle", "equity_foreign", "US68389X1054"),
    Underlying("VZ", "Verizon", "equity_foreign", "US92343V1044"),
    Underlying("MOS", "Mosaic", "equity_foreign", "US61945C1036"),
    Underlying("HAL", "Halliburton", "equity_foreign", "US4062161017"),
    Underlying("Z", "Zillow", "equity_foreign", "US98954M1018"),
    Underlying("SPOT", "Spotify", "equity_foreign", "LU1778762911"),
    Underlying("UBER", "Uber", "equity_foreign", "US90353T1007"),
    Underlying("AAPL", "Apple", "equity_foreign", "US0378331005"),
    Underlying("NVDA", "NVIDIA", "equity_foreign", "US67066G1040"),
    Underlying("TSLA", "Tesla", "equity_foreign", "US88160R1014"),
    # rates, fx, commodities
    Underlying("KEYRATE", "Ключевая ставка Банка России", "rate"),
    Underlying("RUSFAR", "Ставка RUSFAR", "rate"),
    Underlying("RUONIA", "Ставка RUONIA", "rate"),
    Underlying("USDRUB", "Курс USD/RUB", "fx"),
    Underlying("CNYRUB", "Курс CNY/RUB", "fx"),
    Underlying("EURRUB", "Курс EUR/RUB", "fx"),
    Underlying("CHFRUB", "Курс CHF/RUB", "fx"),
    Underlying("GOLD", "Золото", "commodity"),
    Underlying("SILVER", "Серебро", "commodity"),
    Underlying("BRENT", "Нефть Brent", "commodity"),
    # credit reference entities
    Underlying("CR:SBER", "Кредитный риск: Сбербанк", "credit"),
    Underlying("CR:LKOH", "Кредитный риск: ЛУКОЙЛ", "credit"),
    Underlying("CR:RF", "Кредитный риск: Российская Федерация", "credit"),
    Underlying("CR:TBANK", "Кредитный риск: ТБанк", "credit"),
    Underlying("CR:EVRAZ", "Кредитный риск: ЕвразХолдинг Финанс", "credit"),
    Underlying("CR:GMKN", "Кредитный риск: Норильский никель", "credit"),
    Underlying("CR:GAZP", "Кредитный риск: Газпром", "credit"),
]

KNOWN_BY_CODE: dict[str, Underlying] = {u.code: u for u in _KNOWN}
KNOWN_BY_ISIN: dict[str, Underlying] = {u.isin: u for u in _KNOWN if u.isin}
KNOWN_BY_ISIN["PA1436583006"] = KNOWN_BY_CODE["CCL"]  # second ISIN of Carnival in some documents

ISIN_RE = re.compile(r"\b([A-Z]{2}[A-Z0-9]{9}\d)\b")

# (pattern over lower-cased text, code); checked in order, every match is added once
_KEYWORDS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"ключев\w* ставк"), "KEYRATE"),
    (re.compile(r"rusfar"), "RUSFAR"),
    (re.compile(r"ruonia"), "RUONIA"),
    (re.compile(r"usd\s*/\s*rub|usdrub|курс доллара"), "USDRUB"),
    (re.compile(r"chf\s*/\s*rub|chfrub"), "CHFRUB"),
    (re.compile(r"cny\s*/\s*rub|cnyrub|курс юаня"), "CNYRUB"),
    (re.compile(r"eur\s*/\s*rub|eurrub|курс евро"), "EURRUB"),
    (re.compile(r"золот"), "GOLD"),
    (re.compile(r"\bmchi\b"), "MCHI"),
    (re.compile(r"ixyntr"), "IXYNTR"),
    (re.compile(r"ixcntr"), "IXCNTR"),
    (re.compile(r"sbrbcmi2"), "SBRBCMI2"),
    (re.compile(r"sbrbcpi2"), "SBRBCPI2"),
    (re.compile(r"sbrfbmi"), "SBRFBMI"),
    (re.compile(r"sberfbpi"), "SBERFBPI"),
    (re.compile(r"sberfbri"), "SBERFBRI"),
    (re.compile(r"индекс мосбиржи|imoex"), "IMOEX"),
]

# credit reference entity ("Контрольное лицо – …")
_CREDIT: list[tuple[re.Pattern, str]] = [
    (re.compile(r"сбербанк"), "CR:SBER"),
    (re.compile(r"лукойл"), "CR:LKOH"),
    (re.compile(r"российская федерация"), "CR:RF"),
    (re.compile(r"тбанк|т-банк"), "CR:TBANK"),
    (re.compile(r"евраз"), "CR:EVRAZ"),
    (re.compile(r"норильский никель"), "CR:GMKN"),
    (re.compile(r"газпром"), "CR:GAZP"),
]


# company names (lower-cased text) → ticker; used when the description has no ISIN
_NAMES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"газпром нефт"), "SIBN"),
    (re.compile(r"газпром(?!\s*нефт)(?!бан)"), "GAZP"),
    (re.compile(r"лукойл"), "LKOH"),
    (re.compile(r"сбербанк|\bсбер\b"), "SBER"),
    (re.compile(r"яндекс"), "YDEX"),
    (re.compile(r"новатэк"), "NVTK"),
    (re.compile(r"роснефт"), "ROSN"),
    (re.compile(r"татнефт"), "TATN"),
    (re.compile(r"норильск\w* никел|норникел"), "GMKN"),
    (re.compile(r"алроса"), "ALRS"),
    (re.compile(r"аэрофлот"), "AFLT"),
    (re.compile(r"русгидро"), "HYDR"),
    (re.compile(r"\bвтб\b"), "VTBR"),
    # no name rule for MOEX: «ПАО Московская Биржа» in passports is almost always the exchange or index
    # calculation agent, not the underlying (shares of MOEX are found by ISIN)
    (re.compile(r"\bозон\b|\bozon\b"), "OZON"),
    (re.compile(r"икс 5|\bx5\b"), "X5"),
    (re.compile(r"т-технолог"), "T"),
    (re.compile(r"\bмтс\b"), "MTSS"),
    (re.compile(r"полюс"), "PLZL"),
    (re.compile(r"северстал"), "CHMF"),
    (re.compile(r"магнит\b"), "MGNT"),
    (re.compile(r"транснефт"), "TRNFP"),
    (re.compile(r"сургутнефтегаз"), "SNGS"),
    (re.compile(r"\bвуш\b|whoosh"), "WUSH"),
    (re.compile(r"совкомбанк"), "SVCB"),
    (re.compile(r"хэдхантер|headhunter"), "HEAD"),
    (re.compile(r"фосагро"), "PHOR"),
    (re.compile(r"русал"), "RUAL"),
    (re.compile(r"\bнлмк\b"), "NLMK"),
    (re.compile(r"афк система"), "AFKS"),
    (re.compile(r"юнипро"), "UPRO"),
    (re.compile(r"распадск"), "RASP"),
    (re.compile(r"ofz 26248|офз 26248|офз-пд 26248|\b26248\b"), "SU26248"),
    (re.compile(r"офз 26230|\b26230\b"), "SU26230"),
    (re.compile(r"офз 26249|\b26249\b"), "SU26249"),
]
# upper-case tickers written in the text (SBER, LKOH …): only unambiguous codes of 3+ letters
_TICKER_RE = re.compile(r"(?<![A-Za-z0-9.:])([A-Z][A-Z0-9]{2,7})(?![A-Za-z0-9])")
# codes that usually name something else in passports («MOEX (TQBR, цена закрытия)» is the exchange)
_TICKER_STOP = {"MOEX"}


def extract_underlyings(text: str | None) -> list[Underlying]:
    """Best-effort list of underlyings mentioned in a free-text description:
    credit reference entity, ISINs, explicit tickers, then rates/indices/company names."""
    if not text:
        return []
    found: dict[str, Underlying] = {}
    low = text.lower()
    credit = False
    m = re.search(r"контрольн\w* лиц\w*\s*[–—-]?\s*(.{0,80})", low)
    if m:
        for pattern, code in _CREDIT:
            if pattern.search(m.group(1)):
                found.setdefault(code, KNOWN_BY_CODE[code])
                credit = True
                break
    for isin in ISIN_RE.findall(text):
        if isin.startswith("SU"):  # Moscow Exchange bond codes (SU26248RMFS3) look like ISINs
            continue
        u = KNOWN_BY_ISIN.get(isin)
        if u is None:
            u = Underlying(isin, isin, "other", isin)
        found.setdefault(u.code, u)
    for ticker in _TICKER_RE.findall(text):
        u = KNOWN_BY_CODE.get(ticker)
        if u is not None and u.kind != "credit" and ticker not in _TICKER_STOP and ticker not in found:
            if u.kind == "equity_foreign" and KNOWN_BY_CODE.get(ticker + ".US"):
                continue
            found.setdefault(u.code, u)
    for pattern, code in _KEYWORDS:
        if pattern.search(low):
            found.setdefault(code, KNOWN_BY_CODE[code])
    if not credit:
        for pattern, code in _NAMES:
            if pattern.search(low):
                found.setdefault(code, KNOWN_BY_CODE[code])
    return list(found.values())
