from datetime import date

import pytest

from funds_service import periods as per


@pytest.mark.parametrize(
    "code, kind, norm",
    [
        ("2024-Q1", "quarter", "2024-Q1"),
        ("2024-q4", "quarter", "2024-Q4"),
        ("2025", "year", "2025"),
        ("2026-11", "month", "2026-11"),
        ("12M", "trailing", "12M"),
        ("36m", "trailing", "36M"),
        ("SI", "inception", "SI"),
    ],
)
def test_parse(code, kind, norm):
    p = per.parse(code)
    assert p is not None and p.kind == kind and p.code == norm


@pytest.mark.parametrize("code", ["2024-Q5", "2026-13", "5M", "YTD", "", "2024Q1"])
def test_parse_unknown(code):
    assert per.parse(code) is None


def test_partial_and_titles():
    year = per.parse("2026")
    assert per.is_partial(year, date(2026, 11, 30))
    assert not per.is_partial(year, date(2026, 12, 30))
    assert not per.is_partial(year, None)
    assert per.title("2026", partial=True, end=date(2026, 11, 30)) == "2026 г. (по 30.11.2026)"
    assert per.title("2024-Q1") == "1 кв. 2024"
    assert per.title("12M") == "12 мес."
    assert per.title("36M") == "3 года"
    assert per.title("60M") == "5 лет"
    assert per.title("3M") == "3 мес."
    assert per.title("2026-11") == "ноябрь 2026"


def test_sort_order():
    codes = ["12M", "2025", "2025-Q4", "2026-Q1", "2024", "3M", "SI", "2025-12"]
    assert sorted(codes, key=per.sort_key) == ["2024", "2025-12", "2025-Q4", "2025", "2026-Q1", "3M", "12M", "SI"]


@pytest.mark.parametrize(
    "label, code",
    [
        ("1 кв. 2024", "2024-Q1"),
        ("4 кв. 2026 (до 30.11)", "2026-Q4"),
        ("2024 г.", "2024"),
        ("12 мес.", "12M"),
        ("1 мес.", "1M"),
        ("1 год", "12M"),
        ("3 года", "36M"),
        ("5 лет", "60M"),
        ("ноябрь 2026", "2026-11"),
        ("Январь 2025", "2025-01"),
        ("с начала работы", "SI"),
        ("Итого", None),
        (None, None),
    ],
)
def test_from_label(label, code):
    assert per.from_label(label) == code


@pytest.mark.parametrize("code", ["2024-Q1", "2026", "2026-11", "1M", "12M", "36M", "120M", "SI"])
def test_titles_convert_back(code):
    assert per.from_label(per.title(code)) == code
