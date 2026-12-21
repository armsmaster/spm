"""Period codes of fund figures.

* ``2024-Q1`` – calendar quarter;
* ``2024``    – calendar year (the current year is «с начала года» up to the snapshot date: ``partial``);
* ``2026-11`` – calendar month;
* ``1M`` ``3M`` ``6M`` ``12M`` ``24M`` ``36M`` ``60M`` – trailing months up to the snapshot date;
* ``SI``      – since the fund started.

Figures of a period: NAV at the start and the end, net flow, unit return, payouts, return with payouts, profit.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date

QUARTER_RE = re.compile(r"^(\d{4})-Q([1-4])$")
YEAR_RE = re.compile(r"^(\d{4})$")
MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
TRAILING_RE = re.compile(r"^(1|3|6|12|24|36|60|120)M$")
CODE_PATTERN = r"^(\d{4}(-Q[1-4]|-(0[1-9]|1[0-2]))?|(1|3|6|12|24|36|60|120)M|SI)$"

KIND_TITLES = {
    "quarter": "Квартал",
    "year": "Календарный год",
    "month": "Месяц",
    "trailing": "Скользящий период до даты среза",
    "inception": "С начала работы фонда",
}

MONTHS_RU = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь",
             "ноябрь", "декабрь"]


@dataclass(frozen=True)
class Period:
    code: str
    kind: str  # quarter | year | month | trailing | inception
    year: int | None = None
    quarter: int | None = None
    month: int | None = None
    months: int | None = None  # trailing length

    @property
    def calendar_start(self) -> date | None:
        if self.kind == "quarter":
            return date(self.year, 3 * self.quarter - 2, 1)
        if self.kind == "year":
            return date(self.year, 1, 1)
        if self.kind == "month":
            return date(self.year, self.month, 1)
        return None

    @property
    def calendar_end(self) -> date | None:
        if self.kind == "quarter":
            m = 3 * self.quarter
            return date(self.year, m, calendar.monthrange(self.year, m)[1])
        if self.kind == "year":
            return date(self.year, 12, 31)
        if self.kind == "month":
            return date(self.year, self.month, calendar.monthrange(self.year, self.month)[1])
        return None


def parse(code: str) -> Period | None:
    code = (code or "").strip().upper()
    if m := QUARTER_RE.match(code):
        return Period(code, "quarter", year=int(m.group(1)), quarter=int(m.group(2)))
    if m := YEAR_RE.match(code):
        return Period(code, "year", year=int(m.group(1)))
    if m := MONTH_RE.match(code):
        return Period(code, "month", year=int(m.group(1)), month=int(m.group(2)))
    if m := TRAILING_RE.match(code):
        return Period(code, "trailing", months=int(m.group(1)))
    if code == "SI":
        return Period(code, "inception")
    return None


def normalize(code: str) -> str | None:
    p = parse(code)
    return p.code if p else None


def is_partial(p: Period, end: date | None) -> bool:
    """A calendar period whose figures end well before the period does (the current quarter or year)."""
    if end is None or p.calendar_end is None:
        return False
    slack = {"year": 7, "quarter": 7, "month": 4}[p.kind]
    return (p.calendar_end - end).days > slack


def title(code: str, *, partial: bool = False, end: date | None = None) -> str:
    p = parse(code)
    if p is None:
        return code
    if p.kind == "quarter":
        s = f"{p.quarter} кв. {p.year}"
    elif p.kind == "year":
        s = f"{p.year} г."
    elif p.kind == "month":
        s = f"{MONTHS_RU[p.month - 1]} {p.year}"
    elif p.kind == "trailing":
        s = trailing_title(p.months)
    else:
        s = "с начала работы"
    if partial and p.kind in ("quarter", "year", "month"):
        s += f" (по {end:%d.%m.%Y})" if end else " (неполный)"
    return s


def trailing_title(months: int) -> str:
    if months % 12 == 0:
        years = months // 12
        word = "год" if years == 1 else ("года" if years in (2, 3, 4) else "лет")
        return f"{years} {word}" if years > 1 else "12 мес."
    return f"{months} мес."


def sort_key(code: str) -> tuple:
    """Chronological order: months, quarters and years by their end; trailing periods after them, shortest first."""
    p = parse(code)
    if p is None:
        return (9, code)
    if p.kind in ("quarter", "year", "month"):
        end = p.calendar_end
        # a year sorts after its last quarter and month
        rank = {"month": 0, "quarter": 1, "year": 2}[p.kind]
        return (0, end.toordinal(), rank)
    if p.kind == "trailing":
        return (1, p.months, 0)
    return (2, 0, 0)


# ----------------------------------------------------------------- labels used in analysts' tables
_QUARTER_LABEL = re.compile(r"([1-4])\s*кв\.?\s*(\d{4})", re.I)
_TRAILING_LABEL = re.compile(r"^\s*(\d+)\s*(мес|год|года|лет)\b", re.I)
_MONTH_LABEL = re.compile(r"^\s*(" + "|".join(MONTHS_RU) + r")\s+(\d{4})\b", re.I)
_INCEPTION_LABEL = re.compile(r"^\s*с\s+начала\s+(работы|деятельности)", re.I)


def from_label(label: str | None) -> str | None:
    """«1 кв. 2024» → 2024-Q1; «2024 г.» → 2024; «12 мес.», «1 год» → 12M; «3 года» → 36M; «ноябрь 2026» → 2026-11;
    «с начала работы» → SI (the labels ``title`` gives)."""
    if not label:
        return None
    s = str(label).strip()
    if m := _QUARTER_LABEL.search(s):
        return f"{m.group(2)}-Q{m.group(1)}"
    if m := _TRAILING_LABEL.match(s):
        n, unit = int(m.group(1)), m.group(2).lower()
        months = n if unit.startswith("мес") else n * 12
        return normalize(f"{months}M")
    if m := re.match(r"^\s*(\d{4})\s*г", s):
        return m.group(1)
    if m := _MONTH_LABEL.match(s):
        return f"{m.group(2)}-{MONTHS_RU.index(m.group(1).lower()) + 1:02d}"
    if _INCEPTION_LABEL.match(s):
        return "SI"
    return None


def quarter_of(d: date) -> str:
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"
