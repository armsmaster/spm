import pytest
from pydantic import ValidationError

from funds_service.importer import humanize_errors
from funds_service.normalize import card_diff, card_json, columns, deep_merge, locate_key, name_key, period_rows
from funds_service.schemas import FundIn, ImportIn

BASE = {
    "name": "Первая – Фонд Рублевые сбережения",
    "management_company": "Первая",
    "investfunds_id": 47,
    "fund_type": "ОПИФ",
    "classification": {"asset_class": "Облигации", "management_style": "Активная", "strategy": "Активная, облигации"},
    "payouts": {"policy": "нет"},
    "fees": {"management_pct": 1.5, "infrastructure_pct": 0.15, "other_pct": 0.5},
    "snapshot": {"as_of": "2026-11-30", "nav_mln": 155663.64, "nav_rank": 7},
    "periods": {
        "12m": {"start": "2025-11-30", "end": "2026-11-30", "return_unit_pct": 5.81, "flow_mln": -64320.41},
        "2026": {"start": "2025-12-30", "end": "2026-11-30", "return_unit_pct": 4.8, "return_total_pct": 4.8},
        "2025-Q3": {"nav_end_mln": 201611.06, "return_unit_pct": 4.68},
    },
}


def test_card_normalization():
    f = FundIn.model_validate(BASE)
    assert f.key == "investfunds:47"
    assert f.fund_type == "open"
    assert f.status == "active" and f.investor_access == "undisclosed"
    assert f.classification.asset_class == "bonds"
    assert f.classification.management_style == "active"
    assert f.payouts.policy == "none"
    assert f.fees.ter_pct == 2.15  # sum of the three parts when TER is not given
    assert list(f.periods) == ["2025-Q3", "2026", "12M"]  # normalized codes, chronological order
    assert f.periods["2026"].partial is True  # the year is not over on 30.11
    assert f.periods["12M"].partial is None
    cols = columns(f)
    assert cols["name_key"] == "первая|первая-фонд рублевые сбережения"
    assert cols["payout_policy"] == "none"
    assert cols["ter_pct"] == 2.15
    assert "рублевые сбережения" in cols["search_text"]


def test_effective_total_return():
    rows = {r["code"]: r for r in period_rows(FundIn.model_validate(BASE))}
    # no payouts: return with payouts equals the unit return by definition
    assert rows["12M"]["return_total_pct"] == 5.81
    assert rows["2025-Q3"]["return_total_pct"] == 4.68
    with_payouts = {**BASE, "payouts": {"policy": "ежеквартально"}}
    rows = {r["code"]: r for r in period_rows(FundIn.model_validate(with_payouts))}
    assert rows["12M"]["return_total_pct"] is None  # payouts not given: never replaced by the unit return
    assert rows["2026"]["return_total_pct"] == 4.8


def test_keys():
    assert FundIn.model_validate({**BASE, "investfunds_id": None, "reg_number": "0123-94136543"}).key == "reg:0123-94136543"
    assert FundIn.model_validate({**BASE, "investfunds_id": None}).key == "Первая|Первая – Фонд Рублевые сбережения"
    assert locate_key({"investfunds_id": "47"}) == "investfunds:47"
    assert locate_key({"management_company": "Первая", "name": "X"}) == "Первая|X"
    assert locate_key({"key": " k "}) == "k"
    assert name_key("Первая", "Первая - Накопительный") == name_key("ПЕРВАЯ", "«Первая – Накопительный»")
    assert name_key("ВИМ", "Ёлка") == name_key("вим", "елка")


def test_errors():
    with pytest.raises(ValidationError) as exc:
        FundIn.model_validate({
            **BASE, "fund_type": "что-то", "isin": "XX1", "foo": 1,
            "periods": {"2024-Q5": {}},
            "fees": {"management_pct": "abc"},
        })
    errors = {e["loc"]: e["msg"] for e in humanize_errors(exc.value)}
    assert "неизвестное значение" in errors["fund_type"]
    assert "ISIN" in errors["isin"]
    assert errors["foo"].startswith("неизвестное поле")
    assert "неизвестный код периода" in errors["periods"]
    assert errors["fees.management_pct"].startswith("ожидается число")


def test_period_and_distribution_validation():
    with pytest.raises(ValidationError) as exc:
        FundIn.model_validate({**BASE, "periods": {"12M": {"start": "2026-11-30", "end": "2025-11-30"}}})
    assert "раньше начала" in humanize_errors(exc.value)[0]["msg"]
    with pytest.raises(ValidationError) as exc:
        FundIn.model_validate({**BASE, "distributions": {"30.09.2026": {"amount_per_unit": 18.31}}})
    assert "дата фиксации" in humanize_errors(exc.value)[0]["msg"]
    f = FundIn.model_validate({**BASE, "payouts": {}, "distributions": {
        "2026-09-30": {"amount_per_unit": 18.31, "source_url": "https://investfunds.ru/funds/8710/"},
        "2026-06-30#2": {"amount_per_unit": 1.0},
    }})
    assert list(f.distributions) == ["2026-06-30#2", "2026-09-30"]
    assert f.payouts.policy == "irregular"  # payouts exist but the policy is not stated
    with pytest.raises(ValidationError):
        FundIn.model_validate({**BASE, "distributions": {"2026-02-30": {}}})
    with pytest.raises(ValidationError):
        FundIn.model_validate({**BASE, "distributions": {"2026-09-30": {"source_url": "ftp://x"}}})


def test_diff_and_merge():
    f = FundIn.model_validate(BASE)
    old = card_json(f)
    patch = {"periods": {"2026-Q4": {"flow_mln": 10.0}}, "snapshot": {"nav_mln": 160000.0}}
    merged = deep_merge(old, patch)
    assert set(merged["periods"]) == {"12M", "2026", "2025-Q3", "2026-Q4"}  # merge adds a quarter, keeps the rest
    new = card_json(FundIn.model_validate(merged))
    diff = card_diff(old, new)
    assert diff == {
        "periods.2026-Q4.flow_mln": {"old": None, "new": 10.0},
        "snapshot.nav_mln": {"old": 155663.64, "new": 160000.0},
    }


def test_envelope():
    env = ImportIn.model_validate({"funds": [BASE], "as_of": "2026-11-30"})
    assert env.format == "pfm.funds.v1" and env.mode == "upsert"
    with pytest.raises(ValidationError):
        ImportIn.model_validate({"products": [BASE]})
    with pytest.raises(ValidationError):
        ImportIn.model_validate({"funds": []})
