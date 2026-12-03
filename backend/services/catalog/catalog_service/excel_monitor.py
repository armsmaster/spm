"""Converter of the analysts' Excel «Монитор внешних полок» into an ``spm.products.v1`` upload.

Free-text cells are kept as they are (descriptions, sources, discrepancies); numbers needed for analytics
(target yield, protection level, issue price, risk rating …) are extracted with conservative rules:
when a figure is ambiguous it is left empty rather than guessed.

CLI:  python -m catalog_service.excel_monitor "Монитор внешних полок.xlsx" out.json
"""
from __future__ import annotations

import io
import json
import re
import sys
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook

from . import reference as ref
from .schemas import FORMAT, ISIN_PATTERN

NUM = r"[-−]?\d+(?:[.,]\d+)?"
PCT_PA = re.compile(rf"(?:от\s+)?({NUM})\s*%?\s*(?:(?:–|—|-|до)\s*({NUM})\s*)?%\s*(?:годовых|в\s+год)", re.I)
NOT_DISCLOSED = ("не раскрыт", "не указан", "не подтвержд", "нет данных")


def _num(s: str) -> float:
    return float(s.replace("−", "-").replace(",", "."))


def _text(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _disclosed(v: Any) -> str | None:
    s = _text(v)
    if s is None or s.lower().startswith(NOT_DISCLOSED) or s.lower() in ("нет", "-", "—"):
        return None
    return s


def _date(v: Any) -> str | None:
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = _text(v)
    if s:
        m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", s)
        if m:
            return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
        if m:
            return m.group(0)
    return None


# ------------------------------------------------------------------ field parsers
def target_yield(text: str | None) -> float | None:
    """Declared (maximum) yield, % p.a. Passport scenarios count only when all scenarios coincide;
    examples, historical returns and OFZ yield levels are ignored."""
    if not text or text.strip().lower().startswith(NOT_DISCLOSED):
        return None
    values: list[float] = []
    for m in PCT_PA.finditer(text):
        lo, hi = _num(m.group(1)), (_num(m.group(2)) if m.group(2) else None)
        before = text[max(0, m.start() - 80):m.start()].lower()
        near_before = re.split(r"[;]", before[-45:])[-1]  # same clause only
        after = re.split(r"[;]", text[m.end():m.end() + 45].lower())[0]
        if re.search(r"доходност\w*\s+офз|пример", before) or "историческ" in after or "историческ" in near_before:
            continue
        value = hi if hi is not None else lo
        if value < 1:  # technical coupons like 0,01% годовых
            continue
        if "сценари" in near_before or "сценари" in after:
            ctx = near_before + after
            fixed = "всех" in ctx or "в сценариях" in after or (hi is not None and lo >= 0 and hi - lo < 1)
            if not fixed or "позитивн" in ctx:
                continue
        values.append(value)
    return max(values) if values else None


def coupon_frequency(*texts: str | None) -> str | None:
    t = " ".join(x for x in texts if x).lower()
    for pattern, label in (
        (r"ежедневн", "ежедневно"),
        (r"ежемесячн|каждый месяц|купон каждый месяц", "ежемесячно"),
        (r"ежеквартальн|каждые 3 месяца|раз в квартал", "ежеквартально"),
        (r"раз в полгода|полугод|каждые 6 месяцев", "раз в полгода"),
        (r"ежегодн|раз в год", "ежегодно"),
        (r"в конце срока|при погашении|однократн", "в конце срока"),
    ):
        if re.search(pattern, t):
            return label
    return None


def autocall(text: str | None) -> bool | None:
    t = (text or "").strip().lower()
    if not t or t.startswith(NOT_DISCLOSED):
        return None
    if t.startswith("нет") or re.search(r"автоотзыв\w* (по базовому активу )?нет|нет автоотзыв|без автоотзыв", t):
        return False
    if re.match(r"да[\s:,(]", t) or t == "да" or re.search(
        r"автоотзыв|автоколл|автозаверш|автопрекращ|автоматическ\w+ (досрочн|прекращ)|барьер\w* отзыва|"
        r"прекращается досрочно|досрочно прекращ|досрочное прекращение|формально предусмотрен|досрочное погашение при",
        t,
    ):
        return True
    return None


def protection(text: str | None) -> dict[str, Any]:
    t = (text or "").strip().lower()
    out: dict[str, Any] = {"description": _text(text)}
    nums = [_num(x) for x in re.findall(rf"({NUM})\s*%", t)]
    if not t or t.startswith(NOT_DISCLOSED):
        out["type"] = "undisclosed"
    elif t.startswith("100%") or t.startswith("полная"):
        out.update(type="full", level_pct=100.0)
    elif t.startswith("условн"):
        out.update(type="conditional", level_pct=nums[0] if nums else None)
    elif t.startswith("частичн"):
        out.update(type="partial", level_pct=nums[0] if nums else None)
    elif t.startswith("нет"):
        out["type"] = "none"
    elif nums:
        out.update(type="full" if nums[0] >= 100 else "partial", level_pct=nums[0])
    else:
        out["type"] = "undisclosed"
    return {k: v for k, v in out.items() if v is not None}


def risk_rating(v: Any) -> int | None:
    m = re.match(r"\s*(\d)\s*(из\s*7)?", str(v or ""))
    return int(m.group(1)) if m and 1 <= int(m.group(1)) <= 7 else None


def first_pct(v: Any) -> float | None:
    if isinstance(v, (int, float)):
        return float(v) * 100 if v <= 2 else float(v)
    m = re.search(rf"({NUM})\s*%", str(v or ""))
    return _num(m.group(1)) if m else None


def amount(v: Any) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or "").replace(" ", " ")
    m = re.search(r"(\d{1,3}(?:[ ]\d{3})+|\d+)(?:[.,](\d+))?", s)
    if not m:
        return None
    return float(m.group(1).replace(" ", "") + (f".{m.group(2)}" if m.group(2) else ""))


def currency(text: str | None) -> str | None:
    t = (text or "").lower()
    # the currency of the contract comes first in texts like «доллар США (валюта контракта); расчёты – рубль»
    hits = [(t.find(w), code) for w, code in (("доллар", "USD"), ("usd", "USD"), ("юан", "CNY"), ("cny", "CNY"),
                                                ("евро", "EUR"), ("eur", "EUR"), ("франк", "CHF"), ("рубл", "RUB"),
                                                ("rub", "RUB")) if w in t]
    return min(hits)[1] if hits else None


def legal_form(text: str | None) -> str | None:
    t = (text or "").lower()
    if not t:
        return None
    if "внебиржев" in t:
        return "otc_contract"
    if "со структурным доходом" in t or t.startswith("биржевая облигация") or "иос" in t[:5]:
        return "bond_structured_income"
    if "структурн" in t:
        return "structured_bond"
    return "other"


def min_investment(text: str | None, nominal: float | None) -> float | None:
    t = (text or "").lower().replace(" ", " ")
    if not t or t.startswith(NOT_DISCLOSED):
        return None
    n = amount(t)
    if n is None:
        return None
    if re.search(r"облигац|шт", t) and nominal:
        return n * nominal
    if re.search(r"руб|₽|доллар|usd|юан|cny|евро", t):
        return n
    return None


def placed_quantity(*texts: str | None) -> int | None:
    for t in texts:
        m = re.search(r"размещено\s+(\d[\d\s ]*)\s*шт", t or "", re.I)
        if m:
            return int(re.sub(r"\D", "", m.group(1)))
    return None


def series_and_name(group: str, series: str) -> tuple[str, str | None]:
    m = re.match(r"\s*Карточка\s+(\d+)\s*«(.+?)»", series)
    if m:
        return m.group(1), m.group(2).strip()
    m = re.match(r"\s*(.+?)\s*«(.+?)»\s*$", series)
    if m:
        return m.group(1), m.group(2).strip()
    return series.strip(), None


def link_kind(purpose: str) -> str:
    p = purpose.lower()
    if "паспорт" in p or "кид" in p or "ключевая информация" in p:
        return "passport_site"
    if "мосбирж" in p or "moex" in p:
        return "moex"
    if "сообщени" in p or "раскрыт" in p or "решение" in p or "условия" in p:
        return "disclosure"
    return "other"


# ------------------------------------------------------------------ workbook
def _find_sheet(wb, required: set[str]):
    for ws in wb.worksheets:
        header = [_text(c.value) for c in next(ws.iter_rows(min_row=1, max_row=1))]
        if required <= {h for h in header if h}:
            return ws, header
    return None, None


def convert_workbook(content: bytes, filename: str | None = None) -> tuple[dict[str, Any], list[str]]:
    try:
        wb = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Не удалось прочитать Excel: {exc}") from None
    ws, header = _find_sheet(wb, {"Группа", "Серия", "Вид продукта"})
    if ws is None:
        raise ValueError("В книге нет листа мониторинга: нужны столбцы «Группа», «Серия», «Вид продукта»")
    col = {h: i for i, h in enumerate(header) if h}
    status_col = next((h for h in col if h.lower().startswith("статус")), None)
    as_of = _date(status_col) if status_col else None
    warnings: list[str] = []
    cards: list[dict[str, Any]] = []

    for row in ws.iter_rows(min_row=2):
        def v(name: str) -> Any:
            i = col.get(name)
            return row[i].value if i is not None and i < len(row) else None

        def link(name: str) -> str | None:
            i = col.get(name)
            if i is None or i >= len(row) or not row[i].hyperlink:
                return None
            target = row[i].hyperlink.target
            return target if target and re.match(r"^https?://", target, re.I) else None

        group, series_raw = _text(v("Группа")), _text(v("Серия"))
        if not group or not series_raw:
            continue
        rowno = row[0].row
        series, name = series_and_name(group, series_raw)
        isin = (_text(v("ISIN")) or "").upper()
        if isin and not ISIN_PATTERN.match(isin):
            warnings.append(f"Строка {rowno}: «{isin}» не похож на ISIN — поле оставлено пустым")
            isin = ""

        def classify(classifier: str, value: Any, default: str | None = None) -> str | None:
            s = _text(value)
            code = ref.resolve(classifier, s) if s else None
            if s and code is None:
                warnings.append(f"Строка {rowno} ({group} {series}): неизвестное значение «{s}» ({classifier})")
            return code or default

        nominal_text = _text(v("Номинал"))
        nominal = amount(nominal_text) if _disclosed(nominal_text) else None
        price_text = _text(v("Цена размещения"))
        moderate = v("Умеренный сценарий паспорта, % годовых (метод эмитента)")
        income_text, yield_text = _text(v("Доход / купон")), _text(v("Заявленный ориентир дохода"))
        underlying_text = _text(v("Базовый актив"))
        sources, gaps = _text(v("Подтверждение (стр. документов)")), _text(v("Пробелы"))
        qty = placed_quantity(sources, gaps, _text(v("Расхождения")))
        cur_text = _text(v("Валюта"))
        legal_text = _text(v("Юр. форма"))

        links = []
        for colname, kind in (("Паспорт на сайте", "passport_site"), ("Мосбиржа", "moex"), ("Раскрытие эмитента", "disclosure")):
            url = link(colname)
            if url:
                links.append({"kind": kind, "url": url})

        card: dict[str, Any] = {
            "isin": isin or None,
            "issuer_group": group,
            "issuer": _text(v("Эмитент")),
            "series": series,
            "name": name,
            "status": classify("status", v(status_col) if status_col else None, "otc_active"),
            "dates": {
                "placement": _date(v("Начало размещения")),
                "maturity": _date(v("Погашение (план)")),
                "book_period": _disclosed(v("Сбор заявок")),
            },
            "tenor_years": float(v("Срок, лет")) if isinstance(v("Срок, лет"), (int, float)) else None,
            "classification": {
                "product_type": classify("product_type", v("Вид продукта"), "undisclosed"),
                "subtype": _text(v("Подвид")),
                "mechanics": _text(v("Механика (по документу)")),
            },
            "underlying": {
                "asset_class": classify("asset_class", v("Класс базового актива"), "undisclosed"),
                "description": underlying_text,
                "items": [
                    {k: x for k, x in {"code": u.code, "name": u.name, "kind": u.kind, "isin": u.isin}.items() if x}
                    for u in ref.extract_underlyings(underlying_text)
                ],
            },
            "protection": protection(_text(v("Защита капитала"))),
            "investor_access": classify("investor_access", v("Доступность"), "undisclosed"),
            "income": {
                "description": income_text,
                "target_yield_pa": target_yield(yield_text),
                "target_yield_text": yield_text,
                "coupon_frequency": coupon_frequency(income_text, yield_text),
                "autocall": autocall(_text(v("Автоотзыв"))),
                "autocall_description": _text(v("Автоотзыв")),
            },
            "scenarios": {
                "moderate_pa": round(moderate * 100, 2) if isinstance(moderate, (int, float)) else None,
            },
            "risk_rating": risk_rating(v("Риск-рейтинг")),
            "pricing": {
                "issue_price_pct": first_pct(price_text) if _disclosed(price_text) else None,
                "issue_price_text": price_text,
                "nominal": nominal,
                "nominal_text": nominal_text,
                "min_investment": min_investment(_text(v("Мин. сумма")), nominal),
                "min_investment_text": _text(v("Мин. сумма")),
                "currency": currency(cur_text),
                "currency_text": cur_text if cur_text and cur_text.upper() != "RUB" else None,
            },
            "volume": {
                "placed_quantity": qty,
                "placed_amount": qty * nominal if qty and nominal else None,
            },
            "legal_form": legal_form(legal_text),
            "texts": {
                "description": _text(v("Краткое описание")),
                "investor_view": _disclosed(v("Ожидание инвестора")),
                "key_risks": _text(v("Ключевые риски")),
                "costs": _text(v("Издержки")),
                "early_exit": _text(v("Досрочный выход")),
                "legal_form": legal_text,
            },
            "links": links,
            "quality": {"sources": sources, "discrepancies": _text(v("Расхождения")), "gaps": gaps},
            "analyst": {"score": _text(v("Оценка К1–К5 (заполняет аналитик)")), "comment": _text(v("Комментарий"))},
        }
        cards.append(_clean(card))

    _attach_sources(wb, cards)
    envelope = {
        "format": FORMAT,
        "source": f"Excel «{filename}»" if filename else "Excel «Монитор внешних полок»",
        "as_of": as_of,
        "mode": "upsert",
        "products": cards,
    }
    if not cards:
        raise ValueError("На листе мониторинга нет строк с выпусками")
    return _clean(envelope), warnings


def _attach_sources(wb, cards: list[dict[str, Any]]) -> None:
    """Sheet «Файлы и источники»: original URLs of every document → links of the card."""
    ws, header = _find_sheet(wb, {"ISIN / серия", "Назначение", "Адрес первоисточника"})
    if ws is None:
        return
    col = {h: i for i, h in enumerate(header) if h}
    by_ref: dict[str, dict[str, Any]] = {}
    for c in cards:
        if c.get("isin"):
            by_ref[c["isin"]] = c
        by_ref[f"{c['issuer_group']}|{c['series']}".lower()] = c
    for row in ws.iter_rows(min_row=2, values_only=True):
        ref_value = _text(row[col["ISIN / серия"]])
        purpose = _text(row[col["Назначение"]]) or "Документ"
        url = _text(row[col["Адрес первоисточника"]])
        group = _text(row[col["Группа"]]) if "Группа" in col else None
        if not ref_value or not url or not re.match(r"^https?://", url, re.I):
            continue
        card = by_ref.get(ref_value.upper())
        if card is None and group:
            series, _ = series_and_name(group, ref_value)
            m = re.search(r"\d{6,}", ref_value)
            card = by_ref.get(f"{group}|{series}".lower()) or (by_ref.get(f"{group}|{m.group(0)}".lower()) if m else None)
        if card is None:
            continue
        links = card.setdefault("links", [])
        if len(links) < 50 and all(link["url"] != url for link in links):
            links.append({"kind": link_kind(purpose), "title": purpose[:300], "url": url[:2000]})


def _clean(v: Any) -> Any:
    if isinstance(v, dict):
        out = {k: _clean(x) for k, x in v.items()}
        return {k: x for k, x in out.items() if x not in (None, "", [], {})}
    if isinstance(v, list):
        return [_clean(x) for x in v]
    return v


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    src = argv[1]
    with open(src, "rb") as fh:
        envelope, warnings = convert_workbook(fh.read(), src.replace("\\", "/").rsplit("/", 1)[-1])
    out = json.dumps(envelope, ensure_ascii=False, indent=2)
    if len(argv) > 2:
        with open(argv[2], "w", encoding="utf-8") as fh:
            fh.write(out)
        print(f"Карточек: {len(envelope['products'])}; записано в {argv[2]}", file=sys.stderr)
    else:
        print(out)
    for w in warnings:
        print("ВНИМАНИЕ:", w, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
