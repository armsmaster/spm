"""Converter of the analysts' Excel «Монитор ОПИФ» into a ``pfm.funds.v1`` upload.

Sheets are found by their headers, not by names, so a renamed or reordered sheet still converts:

* main sheet (one row per fund): «Фонд», «Управляющая компания», «СЧА на ДД.ММ.ГГГГ, млн руб.», class, strategy,
  payouts, fees, TER and period columns «<период>: <показатель>», e.g. «2026 г.: доходность пая
  (30.12.2025–30.11.2026)» or «12 мес.: приток / отток, млн руб.»; links to the fund page on the management
  company's site, presentation, documents and investfunds; confirmation, gaps and comment;
* quarters: «СЧА, 1 кв. 2024, млн руб.», «Приток / отток, …», «Доходность пая, …», «Доходность с учётом выплат, …»;
* payouts: «Фонд», «Дата фиксации реестра», «Доход на 1 пай, руб.» … and the table «Фонд | Показатель | 1 мес. |
  3 мес. | 6 мес. | 1 год | 3 года» (official returns with payouts published by the management company);
* gaps and discrepancies: «Фонд», «Что не так», «Комментарий».

Percent cells are Excel fractions (0.1423 → 14.23%); money is in million roubles. «нет данных», «–», «Н/Д» are
empty values. The simpler list «ОПИФ с СЧА от 1 млрд» (fund, company, NAV, class, rank, investfunds link)
converts too.

CLI:  python -m funds_service.excel_monitor "Монитор ОПИФ.xlsx" out.json
"""
from __future__ import annotations

import io
import json
import re
import sys
from datetime import date, datetime
from typing import Any, Iterable

from openpyxl import load_workbook

from . import periods as per
from . import reference as ref
from .normalize import name_key
from .schemas import FORMAT

EMPTY = {"", "–", "—", "-", "нет данных", "н/д", "n/a", "na", "нет"}
DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
RANGE_RE = re.compile(r"(\d{2}\.\d{2}\.\d{4})\s*[–—-]\s*(\d{2}\.\d{2}\.\d{4})")
INVESTFUNDS_RE = re.compile(r"^https?://(?:www\.)?investfunds\.ru/funds/(\d+)/?", re.I)

# metric of a period column, by the words of its header (checked in order)
PERIOD_METRICS: list[tuple[str, str]] = [
    ("доходность с учетом выплат", "return_total_pct"),
    ("доходность пая", "return_unit_pct"),
    ("выплаты пайщикам", "payouts_pct"),
    ("приток", "flow_mln"),
    ("прибыль", "profit_mln"),
    ("источник", "source"),  # the site's own export: where the figures of the period come from
]
QUARTER_METRICS: list[tuple[str, str]] = [
    ("сча", "nav_end_mln"),
    ("приток", "flow_mln"),
    ("доходность с учетом выплат", "return_total_pct"),
    ("доходность пая", "return_unit_pct"),
]
PCT_FIELDS = {"return_total_pct", "return_unit_pct", "payouts_pct"}
OFFICIAL_METRICS = {
    "динамика пая": "return_unit_pct",
    "доход от выплат": "payouts_pct",
    "общая доходность": "return_total_pct",
}


# ------------------------------------------------------------------ cell helpers
def _fold(s: Any) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower().replace("ё", "е"))


def _text(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _meaningful(v: Any) -> str | None:
    """Text of a cell unless it is a placeholder («–», «нет данных»)."""
    s = _text(v)
    if s is None or _fold(s) in EMPTY:
        return None
    return s


def _number(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = _text(v)
    if s is None or _fold(s) in EMPTY:
        return None
    s = s.replace(" ", "").replace(" ", "").replace("−", "-").replace(",", ".")
    pct = s.endswith("%")
    try:
        x = float(s.rstrip("%"))
    except ValueError:
        return None
    return x / 100 if pct else x


def _pct(v: Any) -> float | None:
    """Excel fraction → percent (0.1423 → 14.23)."""
    x = _number(v)
    return None if x is None else round(x * 100, 4)


def _mln(v: Any) -> float | None:
    x = _number(v)
    return None if x is None else round(x, 4)


def _date(v: Any) -> str | None:
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = _text(v)
    if s:
        m = DATE_RE.search(s)
        if m:
            try:
                return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
            except ValueError:
                return None
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
        if m:
            return m.group(0)
    return None


def _iso(ddmmyyyy: str) -> str | None:
    return _date(ddmmyyyy)


def _hyperlink(cell) -> str | None:
    if cell is None or not cell.hyperlink:
        return None
    target = cell.hyperlink.target
    return target if target and re.match(r"^https?://", target, re.I) else None


# ------------------------------------------------------------------ field parsers
def payout_policy(text: str | None) -> str | None:
    """«нет» → none; otherwise the first frequency named («ежеквартально; с 2027 г. – ежемесячно» → quarterly)."""
    t = _fold(text)
    if not t:
        return None
    if t.startswith("нет") or t.startswith("без выплат") or t.startswith("не выплач"):
        return "none"
    found = []
    for pattern, code in (
        (r"ежемесячн|раз в месяц|каждый месяц", "monthly"),
        (r"ежекварт|раз в квартал|каждый квартал", "quarterly"),
        (r"раз в полгода|полугод", "semiannual"),
        (r"ежегодн|раз в год", "annual"),
        (r"нерегулярн|по решению", "irregular"),
    ):
        m = re.search(pattern, t)
        if m:
            found.append((m.start(), code))
    return min(found)[1] if found else "undisclosed"


def management_style(strategy: str | None) -> str | None:
    """The analyst writes the style first: «Активная, облигации …», «Пассивная, … следует за индикатором RUSFAR»."""
    t = _fold(strategy)
    if re.match(r"^(активн)", t):
        return "active"
    if re.match(r"^(пассивн|индексн)", t):
        return "passive"
    return None


def benchmark(strategy: str | None) -> str | None:
    """«… Ориентир – индекс корпоративных облигаций МосБиржи (RUCBTRNS).» → the text after «Ориентир»."""
    s = _text(strategy)
    if not s:
        return None
    m = re.search(r"ориентир\w*\s*[–—:-]\s*(.+?)(?:\.\s|;|$)", s, re.I)
    if m:
        return m.group(1).strip().rstrip(".")[:500] or None
    m = re.search(r"следует за\s+(?:индикатором\s+|индексом\s+|ставкой\s+)?(.+?)(?:\s*\(|\.\s|;|,|$)", s, re.I)
    if m:
        return m.group(1).strip().rstrip(".")[:500] or None
    return None


def document_link_kind(text: str | None) -> str:
    t = _fold(text)
    if "кид" in t or "ключев" in t:
        return "kid"
    if "раскрыт" in t:
        return "disclosure"
    if "правил" in t:
        return "rules"
    return "documents"


def period_header(header: str) -> tuple[str, str, str | None, str | None] | None:
    """«2026 г.: доходность пая (30.12.2025–30.11.2026)» → ("2026", "return_unit_pct", "2025-12-30", "2026-11-30")."""
    if ":" not in header:
        return None
    label, rest = header.split(":", 1)
    code = per.from_label(label)
    if code is None:
        return None
    metric_text = _fold(rest)
    metric = next((m for words, m in PERIOD_METRICS if metric_text.startswith(words)), None)
    if metric is None:
        return None
    start = end = None
    if m := RANGE_RE.search(rest):
        start, end = _iso(m.group(1)), _iso(m.group(2))
    return code, metric, start, end


def quarter_header(header: str) -> tuple[str, str] | None:
    """«Доходность пая, 1 кв. 2024» → ("2024-Q1", "return_unit_pct")."""
    h = _fold(header)
    if "кв" not in h:
        return None
    code = per.from_label(header)
    if code is None or per.parse(code).kind != "quarter":
        return None
    metric = next((m for words, m in QUARTER_METRICS if h.startswith(words) or f" {words}" in h[:40]), None)
    return (code, metric) if metric else None


# ------------------------------------------------------------------ workbook
class _Sheet:
    def __init__(self, ws, header_row: int, header: list[str | None]):
        self.ws = ws
        self.header_row = header_row
        self.header = header
        self.col = {}
        for i, h in enumerate(header):
            if h and _fold(h) not in self.col:
                self.col[_fold(h)] = i

    def find(self, *names: str, startswith: bool = False) -> int | None:
        for name in names:
            n = _fold(name)
            if not startswith and n in self.col:
                return self.col[n]
            if startswith:
                for h, i in self.col.items():
                    if h.startswith(n):
                        return i
        return None

    def rows(self) -> Iterable[tuple]:
        return self.ws.iter_rows(min_row=self.header_row + 1)


def _header(ws, row: int) -> list[str | None]:
    return [_text(c.value) for c in next(ws.iter_rows(min_row=row, max_row=row))]


def _find_sheets(wb, test) -> list[_Sheet]:
    out = []
    for ws in wb.worksheets:
        if ws.max_row < 2:
            continue
        header = _header(ws, 1)
        if test({_fold(h) for h in header if h}, header):
            out.append(_Sheet(ws, 1, header))
    return out


def _is_main(folded: set[str], header: list) -> bool:
    return "фонд" in folded and "управляющая компания" in folded and any(
        re.match(r"^сча на \d{2}\.\d{2}\.\d{4}", h) for h in folded
    )


def _is_quarters(folded: set[str], header: list) -> bool:
    return "фонд" in folded and sum(1 for h in header if h and quarter_header(h)) >= 2


def _is_payouts(folded: set[str], header: list) -> bool:
    return "фонд" in folded and "дата фиксации реестра" in folded


def _is_gaps(folded: set[str], header: list) -> bool:
    return "фонд" in folded and "что не так" in folded


def convert_workbook(content: bytes, filename: str | None = None) -> tuple[dict[str, Any], list[str]]:
    try:
        wb = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Не удалось прочитать Excel: {exc}") from None
    mains = _find_sheets(wb, _is_main)
    if not mains:
        raise ValueError(
            "В книге нет листа с фондами: нужны столбцы «Фонд», «Управляющая компания» и «СЧА на ДД.ММ.ГГГГ, млн руб.»"
        )
    main = mains[0]
    warnings: list[str] = []
    cards, as_of = _main_cards(main, warnings)
    if not cards:
        raise ValueError(f"На листе «{main.ws.title}» нет строк с фондами")
    by_name = {name_key(c["management_company"], c["name"]): c for c in cards}
    by_fund = {}
    for c in cards:
        by_fund.setdefault(name_key(None, c["name"]), []).append(c)

    def lookup(fund: str | None, company: str | None, where: str) -> dict[str, Any] | None:
        if not fund:
            return None
        card = by_name.get(name_key(company, fund)) if company else None
        if card is None:
            same = by_fund.get(name_key(None, fund)) or []
            card = same[0] if len(same) == 1 else None
        if card is None:
            warnings.append(f"{where}: фонд «{fund}» не найден на листе «{main.ws.title}» – строка пропущена")
        return card

    for sheet in _find_sheets(wb, _is_quarters):
        if sheet.ws is not main.ws:
            _quarters(sheet, lookup, warnings)
    for sheet in _find_sheets(wb, _is_payouts):
        _payouts(sheet, lookup, warnings)
    for ws in wb.worksheets:
        _official_returns(ws, lookup, warnings)
    for sheet in _find_sheets(wb, _is_gaps):
        _gaps(sheet, lookup)

    envelope = {
        "format": FORMAT,
        "source": f"Excel «{filename}»" if filename else "Excel «Монитор ОПИФ»",
        "as_of": as_of,
        "mode": "upsert",
        "funds": [_clean(c) for c in cards],
    }
    return _clean(envelope), warnings


def _main_cards(sh: _Sheet, warnings: list[str]) -> tuple[list[dict[str, Any]], str | None]:
    i_fund, i_company = sh.find("Фонд"), sh.find("Управляющая компания")
    i_nav = sh.find("СЧА на", startswith=True)
    nav_header = sh.header[i_nav]
    as_of = _date(nav_header)
    i_class = sh.find("Класс активов", "Объект инвестирования")
    i_type = sh.find("Тип фонда")
    i_strategy = sh.find("Тип стратегии", startswith=True)
    i_spec, i_geo = sh.find("Специализация"), sh.find("География")
    i_payouts = sh.find("Выплаты дохода пайщикам", "Выплаты дохода")
    i_rank = sh.find("Место", startswith=True)
    rank_universe = None
    if i_rank is not None:
        m = re.search(r"(среди .+|\(.+\))$", sh.header[i_rank])
        rank_universe = m.group(1) if m else None
        if rank_universe and rank_universe.startswith("("):
            rank_universe = rank_universe[1:-1].strip()
    i_fee, i_infra = sh.find("Вознаграждение УК", startswith=True), sh.find("Спецдепозитарий", startswith=True)
    i_other, i_ter = sh.find("Прочие расходы", startswith=True), sh.find("TER", startswith=True)
    i_uk_page = sh.find("Страница фонда на сайте УК")
    i_uk_status = sh.find("Ссылка на УК: статус", "Ссылка на УК")
    i_presentation = sh.find("Презентация / обзор", "Презентация")
    i_docs = sh.find("Документы, КИД", "Документы")
    i_investfunds = sh.find("Investfunds", "Страница фонда на investfunds")
    i_payout_source = sh.find("Источник данных о выплатах")
    i_confirm, i_gaps, i_comment = sh.find("Подтверждение"), sh.find("Пробелы"), sh.find("Комментарий")
    # columns of the site's own export (round trip): key, per-fund snapshot date, discrepancies, analyst notes
    i_key, i_as_of, i_discrepancies = sh.find("Ключ"), sh.find("Дата среза СЧА"), sh.find("Расхождения")
    i_score, i_analyst, i_tags = sh.find("Оценка аналитика"), sh.find("Комментарий аналитика"), sh.find("Метки")
    i_status, i_access = sh.find("Статус фонда"), sh.find("Для кого", "Доступность")
    i_style, i_benchmark = sh.find("Стиль управления"), sh.find("Ориентир (бенчмарк)", "Ориентир", "Бенчмарк")

    period_cols: list[tuple[int, str, str, str | None, str | None]] = []
    for i, h in enumerate(sh.header):
        if h and (p := period_header(h)):
            period_cols.append((i, *p))

    if i_type is None:
        warnings.append("В таблице нет столбца «Тип фонда» – все фонды записаны как ОПИФ (открытые)")
    cards: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in sh.rows():
        def cell(i: int | None):
            return row[i] if i is not None and i < len(row) else None

        def v(i: int | None) -> Any:
            c = cell(i)
            return c.value if c is not None else None

        fund, company = _text(v(i_fund)), _text(v(i_company))
        if not fund or not company or _fold(fund).startswith("итого"):
            continue
        rowno = row[0].row
        nk = name_key(company, fund)
        if nk in seen:
            warnings.append(f"Строка {rowno}: фонд «{fund}» ({company}) повторяется – вторая строка пропущена")
            continue
        seen.add(nk)

        def classify(classifier: str, value: Any, default: str | None = None) -> str | None:
            s = _meaningful(value)
            code = ref.resolve(classifier, s) if s else None
            if s and code is None:
                warnings.append(f"Строка {rowno} («{fund}»): неизвестное значение «{s}» ({classifier})")
            return code or default

        strategy = _meaningful(v(i_strategy))
        payout_text = _text(v(i_payouts))
        nav = _mln(v(i_nav))
        investfunds_url = _hyperlink(cell(i_investfunds))
        investfunds_id = None
        if investfunds_url:
            m = INVESTFUNDS_RE.match(investfunds_url)
            if m:
                investfunds_id = int(m.group(1))
            else:
                warnings.append(f"Строка {rowno} («{fund}»): ссылка investfunds без номера фонда – {investfunds_url}")

        periods: dict[str, dict[str, Any]] = {}
        for i, code, metric, start, end in period_cols:
            if metric == "source":
                value = _meaningful(v(i))
            else:
                value = _pct(v(i)) if metric in PCT_FIELDS else _mln(v(i))
            p = periods.setdefault(code, {})
            if start and end:
                p.setdefault("start", start)
                p.setdefault("end", end)
            if value is not None:
                p[metric] = value
        for code, p in list(periods.items()):
            if not any(k not in ("start", "end", "source") for k in p):
                del periods[code]  # dates or a note only: no figures for this fund
            elif p.get("end") and p["end"] == as_of and nav is not None:
                p["nav_end_mln"] = nav  # the period ends on the snapshot date: NAV at its end is the snapshot NAV

        links = []
        for i, kind in ((i_uk_page, "uk_page"), (i_presentation, "presentation"), (i_docs, None),
                        (i_investfunds, "investfunds")):
            url = _hyperlink(cell(i))
            if not url:
                continue
            text = _meaningful(v(i))
            links.append({
                "kind": kind or document_link_kind(text),
                "title": text if text and _fold(text) not in ("investfunds", "сайт ук") else None,
                "url": url[:2000],
            })

        gaps = _meaningful(v(i_gaps))
        presentation_text = _meaningful(v(i_presentation))
        if presentation_text and not _hyperlink(cell(i_presentation)) and "презентац" not in _fold(gaps):
            note = f"презентация / обзор: {presentation_text}"
            gaps = f"{gaps}; {note}" if gaps else note

        fund_as_of = _date(v(i_as_of)) or as_of
        if fund_as_of != as_of:
            for p in periods.values():
                if p.get("nav_end_mln") == nav and p.get("end") == as_of:
                    del p["nav_end_mln"]
        card: dict[str, Any] = {
            "key": _meaningful(v(i_key)),
            "name": fund,
            "management_company": company,
            "investfunds_id": investfunds_id,
            "fund_type": classify("fund_type", v(i_type), "open"),
            "status": classify("status", v(i_status), "active"),
            "investor_access": classify("investor_access", v(i_access)),
            "classification": {
                "asset_class": classify("asset_class", v(i_class), "undisclosed"),
                "specialization": _meaningful(v(i_spec)),
                "geography": _meaningful(v(i_geo)),
                "strategy": strategy,
                "management_style": classify("management_style", v(i_style)) if i_style is not None
                else management_style(strategy),
                "benchmark": _meaningful(v(i_benchmark)) if i_benchmark is not None else benchmark(strategy),
            },
            "payouts": {
                "policy": payout_policy(payout_text),
                "description": payout_text,
                "source": _meaningful(v(i_payout_source)),
            },
            "fees": {
                "management_pct": _pct(v(i_fee)),
                "infrastructure_pct": _pct(v(i_infra)),
                "other_pct": _pct(v(i_other)),
                "ter_pct": _pct(v(i_ter)),
            },
            "snapshot": {
                "as_of": fund_as_of,
                "nav_mln": nav,
                "nav_rank": int(v(i_rank)) if isinstance(v(i_rank), (int, float)) else None,
                "nav_rank_universe": rank_universe,
            },
            "periods": periods,
            "links": links,
            "quality": {
                "uk_link_status": classify("uk_link_status", v(i_uk_status)),
                "sources": _meaningful(v(i_confirm)),
                "gaps": gaps,
                "discrepancies": _meaningful(v(i_discrepancies)),
                "comment": _meaningful(v(i_comment)),
            },
        }
        if i_score is not None or i_analyst is not None:
            card["analyst"] = {"score": _meaningful(v(i_score)), "comment": _meaningful(v(i_analyst))}
        if i_tags is not None:
            card["tags"] = [t.strip() for t in str(v(i_tags) or "").split(",") if t.strip()]
        cards.append(card)
    return cards, as_of


def _quarters(sh: _Sheet, lookup, warnings: list[str]) -> None:
    i_fund, i_company = sh.find("Фонд"), sh.find("Управляющая компания")
    cols = [(i, *q) for i, h in enumerate(sh.header) if h and (q := quarter_header(h))]
    for row in sh.rows():
        fund = _text(row[i_fund].value) if i_fund is not None and i_fund < len(row) else None
        company = _text(row[i_company].value) if i_company is not None and i_company < len(row) else None
        if not fund or _fold(fund).startswith("итого") or not company:
            continue
        card = lookup(fund, company, f"Лист «{sh.ws.title}», строка {row[0].row}")
        if card is None:
            continue
        periods = card.setdefault("periods", {})
        for i, code, metric in cols:
            value = _pct(row[i].value) if metric in PCT_FIELDS else _mln(row[i].value)
            if value is None:
                continue
            periods.setdefault(code, {}).setdefault(metric, value)


def _payouts(sh: _Sheet, lookup, warnings: list[str]) -> None:
    i_fund, i_company = sh.find("Фонд"), sh.find("Управляющая компания")
    i_period, i_date = sh.find("Квартал", "Период"), sh.find("Дата фиксации реестра")
    i_amount = sh.find("Доход на 1 пай", startswith=True)
    i_pct = sh.find("% к цене пая", startswith=True)
    i_units = sh.find("Число паёв", "Число паев", startswith=True)
    i_sum = sh.find("Сумма выплаты", startswith=True)
    i_source, i_status, i_comment = sh.find("Источник"), sh.find("Статус"), sh.find("Комментарий")

    def val(row, i):
        return row[i].value if i is not None and i < len(row) else None

    def is_payout(row) -> bool:
        return bool(_text(val(row, i_fund)) and _date(val(row, i_date))
                    and (_number(val(row, i_amount)) is not None or _number(val(row, i_sum)) is not None))

    rows = sh.rows()
    for row in rows:
        def v(i):
            return val(row, i)

        fund = _text(v(i_fund))
        if not fund:
            # the payout list ends at the first empty row; another table may follow – but not more payouts
            skipped = [r[0].row for r in rows if is_payout(r)]
            if skipped:
                listed = ", ".join(str(n) for n in skipped[:5]) + ("…" if len(skipped) > 5 else "")
                warnings.append(
                    f"Лист «{sh.ws.title}»: таблица выплат закончилась на пустой строке {row[0].row}, а ниже ещё есть "
                    f"выплаты (строки {listed}) – они не загружены. Если это продолжение таблицы, удалите пустую строку."
                )
            break
        record_date = _date(v(i_date))
        if record_date is None:
            continue  # «нет данных»: the gap is described in the fund's «Пробелы»
        card = lookup(fund, _text(v(i_company)), f"Лист «{sh.ws.title}», строка {row[0].row}")
        if card is None:
            continue
        dist = card.setdefault("distributions", {})
        key, n = record_date, 2
        while key in dist:
            key, n = f"{record_date}#{n}", n + 1
        dist[key] = {
            "period": _meaningful(v(i_period)),
            "amount_per_unit": _number(v(i_amount)),
            "pct_of_price": _pct(v(i_pct)),
            "units_mln": _mln(v(i_units)),
            "amount_mln": _mln(v(i_sum)),
            "status": _meaningful(v(i_status)),
            "source": _meaningful(v(i_source)),
            "source_url": _hyperlink(row[i_source]) if i_source is not None and i_source < len(row) else None,
            "comment": _meaningful(v(i_comment)),
        }


def _official_returns(ws, lookup, warnings: list[str]) -> None:
    """Table «Фонд | Показатель | 1 мес. | 3 мес. | 6 мес. | 1 год | 3 года» anywhere on a sheet: official returns
    of the management company (unit, payouts, total). Fills trailing periods; never overwrites the main sheet."""
    header_row = None
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
        if _fold(row[0].value) == "фонд" and len(row) > 1 and _fold(row[1].value) == "показатель":
            header_row = row[0].row
            break
    if header_row is None:
        return
    header = _header(ws, header_row)
    cols = [(i, code) for i, h in enumerate(header) if h and (code := per.from_label(h)) and per.parse(code).kind == "trailing"]
    i_source = next((i for i, h in enumerate(header) if _fold(h) == "источник"), None)
    for row in ws.iter_rows(min_row=header_row + 1):
        fund = _text(row[0].value)
        metric = OFFICIAL_METRICS.get(_fold(row[1].value) if len(row) > 1 else "")
        if not fund or metric is None:
            if not fund:
                break
            continue
        card = lookup(fund, None, f"Лист «{ws.title}», строка {row[0].row}")
        if card is None:
            continue
        url = _hyperlink(row[i_source]) if i_source is not None and i_source < len(row) else None
        periods = card.setdefault("periods", {})
        for i, code in cols:
            value = _pct(row[i].value)
            if value is None:
                continue
            p = periods.setdefault(code, {})
            if metric not in p:
                p[metric] = value
                p.setdefault("source", "сайт УК – таблица «Динамика фонда»" + (f": {url}" if url else ""))


def _gaps(sh: _Sheet, lookup) -> None:
    i_fund, i_company = sh.find("Фонд"), sh.find("Управляющая компания")
    i_what, i_comment = sh.find("Что не так"), sh.find("Комментарий")
    for row in sh.rows():
        def v(i):
            return row[i].value if i is not None and i < len(row) else None

        fund = _text(v(i_fund))
        if not fund:
            continue
        what, comment = _meaningful(v(i_what)), _meaningful(v(i_comment))
        if not what and not comment:
            continue
        card = lookup(fund, _text(v(i_company)), f"Лист «{sh.ws.title}», строка {row[0].row}")
        if card is None:
            continue
        line = " – ".join(x for x in (what, comment) if x)
        quality = card.setdefault("quality", {})
        quality["discrepancies"] = f"{quality['discrepancies']}\n{line}" if quality.get("discrepancies") else line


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
        print(f"Фондов: {len(envelope['funds'])}; записано в {argv[2]}", file=sys.stderr)
    else:
        print(out)
    for w in warnings:
        print("ВНИМАНИЕ:", w, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
