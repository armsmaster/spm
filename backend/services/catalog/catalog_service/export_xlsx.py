"""Excel export of the catalog: one row per issue, classifiers as Russian titles."""
from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import reference as ref


def _get(d: dict[str, Any] | None, path: str) -> Any:
    cur: Any = d or {}
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _title(classifier: str, code: str | None) -> str | None:
    return ref.CLASSIFIERS[classifier].get(code, code) if code else None


# (header, width, getter)
COLUMNS: list[tuple[str, int, Any]] = [
    ("Группа", 10, lambda r: r["issuer_group"]),
    ("Эмитент", 28, lambda r: r["issuer"]),
    ("Серия", 22, lambda r: r["series"]),
    ("Название", 26, lambda r: r["name"]),
    ("ISIN", 15, lambda r: r["isin"]),
    ("Статус", 18, lambda r: _title("status", r["status"])),
    ("Начало размещения", 12, lambda r: r["placement_date"]),
    ("Погашение", 12, lambda r: r["maturity_date"]),
    ("Срок, лет", 8, lambda r: r["tenor_years"]),
    ("Вид продукта", 30, lambda r: _title("product_type", r["product_type"])),
    ("Подвид", 24, lambda r: r["subtype"]),
    ("Класс БА", 22, lambda r: _title("asset_class", r["asset_class"])),
    ("Базовые активы", 22, lambda r: ", ".join(r["underlying_codes"] or [])),
    ("Описание БА", 40, lambda r: _get(r.get("data"), "underlying.description")),
    ("Защита", 16, lambda r: _title("protection_type", r["protection_type"])),
    ("Уровень защиты / барьер, %", 10, lambda r: r["protection_level"]),
    ("Доступность", 14, lambda r: _title("investor_access", r["investor_access"])),
    ("Ориентир дохода, % год.", 10, lambda r: r["target_yield_pa"]),
    ("Купон, % год.", 10, lambda r: r["coupon_pa"]),
    ("Умеренный сценарий, % год.", 10, lambda r: r["moderate_pa"]),
    ("Умеренный (сложный %), % год.", 10, lambda r: r["moderate_compound_pa"]),
    ("Автоколл", 8, lambda r: None if r["autocall"] is None else ("да" if r["autocall"] else "нет")),
    ("Риск-рейтинг", 8, lambda r: r["risk_rating"]),
    ("Цена размещения, %", 10, lambda r: r["issue_price_pct"]),
    ("Валюта", 7, lambda r: r["currency"]),
    ("Юр. форма", 22, lambda r: _title("legal_form", r["legal_form"])),
    ("Размещено", 14, lambda r: r["placed_amount"]),
    ("Маржа (последняя оценка), %", 10, lambda r: r.get("last_margin_pct")),
    ("Маржа, % год.", 10, lambda r: r.get("last_margin_pa")),
    ("Доход / купон", 50, lambda r: _get(r.get("data"), "income.description")),
    ("Автоотзыв", 40, lambda r: _get(r.get("data"), "income.autocall_description")),
    ("Краткое описание", 60, lambda r: _get(r.get("data"), "texts.description")),
    ("Ключевые риски", 40, lambda r: _get(r.get("data"), "texts.key_risks")),
    ("Издержки", 40, lambda r: _get(r.get("data"), "texts.costs")),
    ("Оценка аналитика", 10, lambda r: _get(r.get("data"), "analyst.score")),
    ("Комментарий", 40, lambda r: _get(r.get("data"), "analyst.comment")),
    ("Метки", 16, lambda r: ", ".join(r["tags"] or [])),
    ("Ключ", 20, lambda r: r["key"]),
]


def products_workbook(rows: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Выпуски"
    head_fill = PatternFill("solid", fgColor="1F3A5F")
    for ci, (header, width, _) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=ci, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = head_fill
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(ci)].width = width
    ws.row_dimensions[1].height = 42
    for ri, r in enumerate(rows, start=2):
        for ci, (_, _, getter) in enumerate(COLUMNS, start=1):
            value = getter(r)
            cell = ws.cell(row=ri, column=ci, value=value)
            if isinstance(value, str) and value.startswith("="):
                cell.data_type = "s"  # text from uploads must never become a formula
            if hasattr(value, "year"):
                cell.number_format = "DD.MM.YYYY"
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{max(len(rows) + 1, 1)}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
