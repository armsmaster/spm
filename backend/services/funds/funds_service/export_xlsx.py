"""Excel export of the fund catalog in the layout of the analysts' «Монитор ОПИФ».

Sheets: «Монитор» (one row per fund, period blocks), «Кварталы» (NAV, flows and returns by quarter), «Выплаты
дохода» and «Как читать». Percent cells hold fractions with a percent format, money is in million roubles – the
file converts back with ``excel_monitor`` (upload it on the «Загрузка» page to update the catalog).
Style: Aptos Narrow 12, grey header, clickable links.
"""
from __future__ import annotations

import io
from datetime import date
from typing import Any, Callable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import periods as per
from . import reference as ref

FONT = "Aptos Narrow"
HEAD_FILL = PatternFill("solid", fgColor="D9D9D9")
PCT = "0.00%"
# cell text of a link without a title; the converter reads the kind back from it («КИД», «раскрытие» …)
LINK_TEXT = {"uk_page": "сайт УК", "presentation": "презентация", "kid": "КИД", "documents": "документы",
             "disclosure": "раскрытие", "rules": "правила", "investfunds": "investfunds"}
MLN = "#,##0.0"
FEE = "0.00%"


def _get(d: dict[str, Any] | None, path: str) -> Any:
    cur: Any = d or {}
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _title(classifier: str, code: str | None) -> str | None:
    return ref.CLASSIFIERS[classifier].get(code, code) if code else None


def _frac(v: float | None) -> float | None:
    return None if v is None else v / 100


def _link(data: dict[str, Any], *kinds: str) -> dict[str, Any] | None:
    for link in data.get("links") or []:
        if link.get("kind") in kinds:
            return link
    return None


def _fmt_date(s: str | None) -> str | None:
    if not s:
        return None
    d = date.fromisoformat(s)
    return f"{d:%d.%m.%Y}"


def label(code: str) -> str:
    """Header label of a period that ``periods.from_label`` reads back: «2026 г.», «12 мес.», «3 кв. 2026»."""
    p = per.parse(code)
    if p is None:
        return code
    if p.kind == "year":
        return f"{p.year} г."
    if p.kind == "quarter":
        return f"{p.quarter} кв. {p.year}"
    if p.kind == "trailing":
        return per.trailing_title(p.months) if p.months != 12 else "12 мес."
    return per.title(code)


def default_periods(available: list[dict[str, Any]]) -> list[str]:
    """Every period except quarters (they have their own sheet): the latest year and 12 months first, then earlier
    years, the other trailing periods, months and «since inception». Such a file converts back without losing figures."""
    codes = {p["code"] for p in available}
    years = [p["code"] for p in available if p["kind"] == "year"]
    trailing = [p["code"] for p in available if p["kind"] == "trailing" and p["code"] != "12M"]
    months = [p["code"] for p in available if p["kind"] == "month"]
    return (years[-1:] + (["12M"] if "12M" in codes else []) + list(reversed(years[:-1])) + trailing
            + list(reversed(months)) + (["SI"] if "SI" in codes else []))


class _Writer:
    def __init__(self, ws):
        self.ws = ws
        self.font = Font(name=FONT, size=12)
        self.link_font = Font(name=FONT, size=12, color="0563C1", underline="single")

    def header(self, headers: list[tuple[str, int]], height: int = 60) -> None:
        for ci, (text, width) in enumerate(headers, start=1):
            cell = self.ws.cell(row=1, column=ci, value=text)
            cell.font = Font(name=FONT, size=12, bold=True)
            cell.fill = HEAD_FILL
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            self.ws.column_dimensions[get_column_letter(ci)].width = width
        self.ws.row_dimensions[1].height = height

    def cell(self, row: int, col: int, value: Any, fmt: str | None = None, url: str | None = None):
        cell = self.ws.cell(row=row, column=col, value=value)
        if isinstance(value, str) and value.startswith("="):
            cell.data_type = "s"  # text from uploads must never become a formula
        cell.font = self.font
        if fmt and value is not None:
            cell.number_format = fmt
        if url:
            cell.hyperlink = url
            cell.font = self.link_font
            if value is None:
                cell.value = url
        return cell

    def finish(self, n_rows: int, freeze: str = "C2") -> None:
        self.ws.freeze_panes = freeze
        last = get_column_letter(self.ws.max_column)
        self.ws.auto_filter.ref = f"A1:{last}{max(n_rows + 1, 1)}"


def _effective_total(data: dict[str, Any], p: dict[str, Any]) -> float | None:
    if p.get("return_total_pct") is not None:
        return p["return_total_pct"]
    if p.get("return_unit_pct") is not None and _get(data, "payouts.policy") == "none":
        return p["return_unit_pct"]
    return None


def _monitor_sheet(ws, rows: list[dict[str, Any]], period_codes: list[str], available: dict[str, dict]) -> None:
    w = _Writer(ws)
    as_of = max((r["as_of"] for r in rows if r["as_of"]), default=None)
    universe = next((_get(r["data"], "snapshot.nav_rank_universe") for r in rows if _get(r["data"], "snapshot.nav_rank_universe")), None)
    columns: list[tuple[str, int, Callable[[dict], Any], str | None]] = [
        ("№", 5, lambda r: r["_n"], None),
        ("Фонд", 34, lambda r: r["name"], None),
        ("Управляющая компания", 22, lambda r: r["management_company"], None),
        ("Тип фонда", 10, lambda r: ref.FUND_TYPE_SHORT.get(r["fund_type"], r["fund_type"]), None),
        ("Тикер", 12, lambda r: r.get("ticker"), None),
        ("ISIN", 18, lambda r: r.get("isin"), None),
        ("Статус фонда", 12, lambda r: _title("status", r["status"]), None),
        ("Для кого", 14, lambda r: _title("investor_access", r["investor_access"]), None),
        ("Класс активов", 16, lambda r: _title("asset_class", r["asset_class"]), None),
        ("Тип стратегии / философия", 50, lambda r: _get(r["data"], "classification.strategy"), None),
        ("Стиль управления", 14, lambda r: _title("management_style", r["management_style"]), None),
        ("Ориентир (бенчмарк)", 24, lambda r: _get(r["data"], "classification.benchmark"), None),
        ("Специализация", 18, lambda r: r["specialization"], None),
        ("География", 12, lambda r: _get(r["data"], "classification.geography"), None),
        ("Выплаты дохода пайщикам", 24, lambda r: _get(r["data"], "payouts.description")
         or _title("payout_policy", r["payout_policy"]), None),
        (f"СЧА на {as_of:%d.%m.%Y}, млн руб." if as_of else "СЧА на дату среза, млн руб.", 14, lambda r: r["nav_mln"], MLN),
        ("Дата среза СЧА", 12, lambda r: r["as_of"], "DD.MM.YYYY"),
        ("Место по СЧА " + (universe or "(рэнкинг)"), 12, lambda r: r["nav_rank"], None),
        ("Вознаграждение УК, % в год", 12, lambda r: _frac(_get(r["data"], "fees.management_pct")), FEE),
        ("Спецдепозитарий, регистратор и др., % в год", 14, lambda r: _frac(_get(r["data"], "fees.infrastructure_pct")), FEE),
        ("Прочие расходы, % в год", 12, lambda r: _frac(_get(r["data"], "fees.other_pct")), FEE),
        ("TER – суммарные расходы, % в год", 12, lambda r: _frac(_get(r["data"], "fees.ter_pct")), FEE),
    ]
    for code in period_codes:
        info = available.get(code) or {}
        dates = ""
        if info.get("start") and info.get("end"):
            dates = f" ({info['start']:%d.%m.%Y}–{info['end']:%d.%m.%Y})"
        lb = label(code)

        def getter(field: str, code=code):
            def g(r):
                p = (r["data"].get("periods") or {}).get(code) or {}
                if field == "return_total_pct":
                    return _frac(_effective_total(r["data"], p))
                v = p.get(field)
                return _frac(v) if field.endswith("_pct") else v
            return g

        columns += [
            (f"{lb}: доходность пая{dates}", 12, getter("return_unit_pct"), PCT),
            (f"{lb}: выплаты пайщикам, % к цене пая на начало", 12, getter("payouts_pct"), PCT),
            (f"{lb}: доходность с учётом выплат", 12, getter("return_total_pct"), PCT),
            (f"{lb}: приток / отток, млн руб.", 13, getter("flow_mln"), MLN),
            (f"{lb}: прибыль фонда, млн руб. (изменение СЧА − приток + выплаты)", 14, getter("profit_mln"), MLN),
        ]
        if any(((r["data"].get("periods") or {}).get(code) or {}).get("source") for r in rows):
            columns.append((f"{lb}: источник данных", 30, getter("source"), None))
    link_cols = [
        ("Страница фонда на сайте УК", ("uk_page",)),
        ("Презентация / обзор", ("presentation",)),
        ("Документы, КИД", ("kid", "documents", "disclosure", "rules")),
        ("Investfunds", ("investfunds",)),
    ]
    def short_periods(r):
        periods = r["data"].get("periods", {})
        return "; ".join(f"{label(code)} – с {_fmt_date(periods[code]['start'])}" for code in period_codes
                         if periods.get(code, {}).get("from_first_price") and periods[code].get("start"))

    tail = [
        ("Неполные периоды", 32, short_periods, None),
        ("Ссылка на УК: статус", 14, lambda r: _title("uk_link_status", r["uk_link_status"]), None),
        ("Источник данных о выплатах", 24, lambda r: _get(r["data"], "payouts.source"), None),
        ("Подтверждение", 40, lambda r: _get(r["data"], "quality.sources"), None),
        ("Пробелы", 40, lambda r: _get(r["data"], "quality.gaps"), None),
        ("Расхождения", 40, lambda r: _get(r["data"], "quality.discrepancies"), None),
        ("Комментарий", 40, lambda r: _get(r["data"], "quality.comment"), None),
        ("Оценка аналитика", 12, lambda r: _get(r["data"], "analyst.score"), None),
        ("Комментарий аналитика", 40, lambda r: _get(r["data"], "analyst.comment"), None),
        ("Метки", 16, lambda r: ", ".join(r["tags"] or []), None),
        ("Ключ", 18, lambda r: r["key"], None),
    ]
    headers = [(h, wd) for h, wd, _, _ in columns] + [(h, 16) for h, _ in link_cols] + [(h, wd) for h, wd, _, _ in tail]
    w.header(headers, height=90)
    for ri, r in enumerate(rows, start=2):
        r["_n"] = ri - 1
        ci = 1
        for _, _, getter, fmt in columns:
            w.cell(ri, ci, getter(r), fmt)
            ci += 1
        for _, kinds in link_cols:
            link = _link(r["data"], *kinds)
            if link:
                w.cell(ri, ci, link.get("title") or LINK_TEXT.get(link["kind"], "ссылка"), url=link["url"])
            ci += 1
        for _, _, getter, fmt in tail:
            w.cell(ri, ci, getter(r), fmt)
            ci += 1
    w.finish(len(rows))


QUARTER_BLOCKS = [
    ("СЧА, {q}, млн руб.", "nav_end_mln", MLN),
    ("Изменение СЧА, {q}, млн руб.", "nav_change_mln", MLN),
    ("Приток / отток, {q}, млн руб.", "flow_mln", MLN),
    ("Доходность пая, {q}", "return_unit_pct", PCT),
    ("Доходность с учётом выплат, {q}", "return_total_pct", PCT),
]


def _quarters_sheet(ws, rows: list[dict[str, Any]], quarters: list[str]) -> None:
    w = _Writer(ws)
    base = [("№", 5), ("Фонд", 34), ("Управляющая компания", 22), ("Класс активов", 16), ("Выплаты дохода пайщикам", 20)]
    headers = [*base, ("Ключ", 18)]
    for template, _, _ in QUARTER_BLOCKS:
        headers += [(template.format(q=label(code)), 12) for code in quarters]
    w.header(headers, height=60)
    for ri, r in enumerate(rows, start=2):
        values = [ri - 1, r["name"], r["management_company"], _title("asset_class", r["asset_class"]),
                  _get(r["data"], "payouts.description") or _title("payout_policy", r["payout_policy"]), r["key"]]
        for ci, v in enumerate(values, start=1):
            w.cell(ri, ci, v)
        ci = len(values) + 1
        periods = r["data"].get("periods") or {}
        for _, field, fmt in QUARTER_BLOCKS:
            for code in quarters:
                p = periods.get(code) or {}
                if field == "return_total_pct":
                    v = _frac(_effective_total(r["data"], p))
                else:
                    v = p.get(field)
                    v = _frac(v) if field.endswith("_pct") else v
                w.cell(ri, ci, v, fmt)
                ci += 1
    w.finish(len(rows))


def _payouts_sheet(ws, rows: list[dict[str, Any]]) -> None:
    w = _Writer(ws)
    w.header([
        ("Фонд", 34), ("Управляющая компания", 22), ("Квартал", 14), ("Дата фиксации реестра", 14),
        ("Доход на 1 пай, руб.", 12), ("% к цене пая на начало квартала", 12), ("Число паёв на дату фиксации, млн (оценка)", 14),
        ("Сумма выплаты, млн руб. (оценка)", 14), ("Источник", 16), ("Статус", 14), ("Комментарий", 50),
        ("Срок выплаты по источнику", 15), ("Пай на отсечку, ₽", 16), ("СЧА на отсечку, млн ₽", 16), ("Ключ", 18),
    ])
    ri = 2
    for r in rows:
        for key, d in (r["data"].get("distributions") or {}).items():
            record = date.fromisoformat(key.split("#")[0])
            values = [
                (r["name"], None), (r["management_company"], None), (d.get("period"), None), (record, "DD.MM.YYYY"),
                (d.get("amount_per_unit"), "#,##0.00"), (_frac(d.get("pct_of_price")), PCT), (d.get("units_mln"), "#,##0.000"),
                (d.get("amount_mln"), MLN),
            ]
            for ci, (v, fmt) in enumerate(values, start=1):
                w.cell(ri, ci, v, fmt)
            w.cell(ri, 9, d.get("source") or ("источник" if d.get("source_url") else None), url=d.get("source_url"))
            w.cell(ri, 10, d.get("status"))
            w.cell(ri, 11, d.get("comment"))
            w.cell(ri, 12, _fmt_date(d.get("due_date")))
            w.cell(ri, 13, d.get("record_unit_price"))
            w.cell(ri, 14, d.get("record_nav_mln"), MLN)
            w.cell(ri, 15, r["key"])
            ri += 1
    w.finish(ri - 2, freeze="B2")


def _readme_sheet(ws, rows: list[dict[str, Any]], period_codes: list[str], missing: list[str]) -> None:
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 120
    bold = Font(name=FONT, size=12, bold=True)
    normal = Font(name=FONT, size=12)
    ws.cell(row=1, column=1, value="Монитор ПИФ – выгрузка").font = Font(name=FONT, size=14, bold=True)
    as_of = max((r["as_of"] for r in rows if r["as_of"]), default=None)
    lines = [
        ("Фондов", str(len(rows))),
        ("Срез СЧА", f"{as_of:%d.%m.%Y}" if as_of else "нет данных"),
        ("Периоды листа «Монитор»", ", ".join(label(c) for c in period_codes) or "нет данных"),
        ("Как обновить", "Исправьте значения и загрузите файл на странице «Данные → Загрузка»: сайт найдёт фонды по "
                         "столбцу «Ключ» или по паре «Фонд» + «Управляющая компания» и покажет, что изменится."),
        ("Важно", "Загрузка заменяет карточку фонда данными файла: периоды и поля, которых нет в файле, удаляются. "
                  "Поэтому не удаляйте столбцы и листы. На шаге «Проверка» сайт покажет, какие фонды изменятся, – "
                  "загружайте, только если меняется то, что вы правили."),
    ]
    if missing:
        lines.append(("Не загружать обратно", "В файле не все периоды – загрузка удалит из карточек: "
                      + ", ".join(label(c) for c in missing) + ". Для правки выгрузите каталог кнопкой «Excel» без "
                      "выбора периодов."))
    row = 3
    for k, v in lines:
        ws.cell(row=row, column=1, value=k).font = bold
        c = ws.cell(row=row, column=2, value=v)
        c.font = normal
        c.alignment = Alignment(wrap_text=True, vertical="top")
        row += 1
    row += 1
    ws.cell(row=row, column=1, value="Как читать цифры").font = bold
    row += 1
    for item in ref.METHODOLOGY:
        ws.cell(row=row, column=1, value=item["term"]).font = bold
        c = ws.cell(row=row, column=2, value=item["text"])
        c.font = normal
        c.alignment = Alignment(wrap_text=True, vertical="top")
        row += 1
    row += 1
    ws.cell(row=row, column=1, value="Материал не является инвестиционной рекомендацией. Доходность в прошлом не "
                                     "гарантирует доходность в будущем.").font = normal


def funds_workbook(rows: list[dict[str, Any]], available: list[dict[str, Any]], period_codes: list[str] | None = None) -> bytes:
    by_code = {p["code"]: p for p in available}
    codes = [c for c in (period_codes or default_periods(available)) if c in by_code] if available else []
    quarters = [p["code"] for p in available if p["kind"] == "quarter"]
    wb = Workbook()
    _monitor_sheet(wb.active, rows, codes, by_code)
    wb.active.title = "Монитор"
    if quarters:
        _quarters_sheet(wb.create_sheet("Кварталы"), rows, quarters)
    if any(r["data"].get("distributions") for r in rows):
        _payouts_sheet(wb.create_sheet("Выплаты дохода"), rows)
    missing = [c for c in default_periods(available) if c not in codes]
    _readme_sheet(wb.create_sheet("Как читать"), rows, codes, missing)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
