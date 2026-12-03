import pytest
from pydantic import ValidationError

from catalog_service.importer import humanize_errors
from catalog_service.normalize import card_diff, card_json, columns, compound_from_simple, deep_merge, enrich_underlyings, locate_key
from catalog_service.schemas import ImportIn, ProductIn

BASE = {
    "issuer_group": "БКС",
    "series": "1060829",
    "name": "Ежедневный процент",
    "status": "Действующее внебиржевое предложение",
    "dates": {"placement": "2026-11-02", "maturity": "2027-11-02"},
    "classification": {"product_type": "Купонные продукты на актив (автоколлы, барьерные и фиксированные купоны)"},
    "underlying": {"asset_class": "Акции РФ – корзина", "description": "Сбербанк, ЛУКОЙЛ, Яндекс"},
    "protection": {"type": "условная", "level_pct": 70},
    "investor_access": "квал",
    "income": {"target_yield_pa": 24},
    "scenarios": {"moderate_pa": 20, "method": "simple"},
}


def test_card_normalization():
    p = ProductIn.model_validate(BASE)
    assert p.key == "БКС|1060829"
    assert p.status == "otc_active"
    assert p.classification.product_type == "coupon_autocall"
    assert p.underlying.asset_class == "ru_equity_basket"
    assert p.protection.type == "conditional"
    assert p.investor_access == "qualified"
    assert p.tenor_years == 1.0
    enrich_underlyings(p)
    cols = columns(p)
    assert {"SBER", "LKOH", "YDEX"} <= set(cols["underlying_codes"])
    assert cols["moderate_compound_pa"] == 20.0  # one year: simple == compound
    assert "ежедневный процент" in cols["search_text"]


def test_isin_key_and_errors():
    p = ProductIn.model_validate({**BASE, "isin": "ru000a103q99"})
    assert p.key == "RU000A103Q99"
    with pytest.raises(ValidationError) as exc:
        ProductIn.model_validate({**BASE, "status": "что-то", "isin": "XX1", "income": {"target_yield_pa": "abc"}, "foo": 1})
    errors = {e["loc"]: e["msg"] for e in humanize_errors(exc.value)}
    assert "неизвестное значение" in errors["status"]
    assert "ISIN" in errors["isin"]
    assert errors["income.target_yield_pa"].startswith("ожидается число")
    assert errors["foo"].startswith("неизвестное поле")


def test_maturity_before_placement_rejected():
    with pytest.raises(ValidationError):
        ProductIn.model_validate({**BASE, "dates": {"placement": "2027-01-01", "maturity": "2026-01-01"}})


def test_compound():
    assert compound_from_simple(10, 5) == pytest.approx(8.45, abs=0.01)
    assert compound_from_simple(None, 5) is None


def test_diff_and_merge():
    old = card_json(ProductIn.model_validate(BASE))
    patch = {"income": {"target_yield_pa": 25}, "status": "redeemed"}
    merged = card_json(ProductIn.model_validate(deep_merge(old, patch)))
    d = card_diff(old, merged)
    assert d["income.target_yield_pa"] == {"old": 24.0, "new": 25.0}
    assert d["status"] == {"old": "otc_active", "new": "redeemed"}
    assert len(d) == 2
    assert locate_key({"isin": " ru000a103q99 "}) == "RU000A103Q99"
    assert locate_key({"issuer_group": "ВТБ", "series": "Б-1-235"}) == "ВТБ|Б-1-235"


def test_envelope():
    env = ImportIn.model_validate({"format": "spm.products.v1", "products": [BASE]})
    assert env.mode == "upsert"
    with pytest.raises(ValidationError):
        ImportIn.model_validate({"format": "other", "products": [BASE]})
    with pytest.raises(ValidationError):
        ImportIn.model_validate({"products": []})
