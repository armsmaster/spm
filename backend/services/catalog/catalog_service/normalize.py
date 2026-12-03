"""From a validated card (``ProductIn``) to the stored JSON and the derived, indexed columns."""
from __future__ import annotations

from datetime import date
from typing import Any

from . import reference as ref
from .schemas import ProductIn

# Fields the UI edits (analyst opinion, tags): an ``upsert`` keeps them when the upload omits them.
UI_OWNED_FIELDS = ("analyst", "tags")


def card_json(p: ProductIn) -> dict[str, Any]:
    """Canonical JSON of a card: dates as ISO strings, no ``None``/empty values (compact, diff-friendly)."""
    return _compact(p.model_dump(mode="json"))


def _compact(v: Any) -> Any:
    if isinstance(v, dict):
        out = {k: _compact(x) for k, x in v.items()}
        return {k: x for k, x in out.items() if x not in (None, "", [], {})}
    if isinstance(v, list):
        return [_compact(x) for x in v]
    return v


def compound_from_simple(rate_pa: float | None, years: float | None) -> float | None:
    """Simple annual rate over ``years`` → equivalent compound annual rate, both in percent."""
    if rate_pa is None or not years or years <= 0:
        return None
    growth = 1 + rate_pa / 100 * years
    if growth <= 0:
        return -100.0
    return round((growth ** (1 / years) - 1) * 100, 2)


def enrich_underlyings(p: ProductIn) -> None:
    """Fill name/kind/ISIN of known underlyings; extract codes from the description if none are given."""
    if not p.underlying.items and p.underlying.description:
        from .schemas import UnderlyingIn

        p.underlying.items = [
            UnderlyingIn(code=u.code, name=u.name, kind=u.kind, isin=u.isin)
            for u in ref.extract_underlyings(p.underlying.description)
        ]
    for item in p.underlying.items:
        known = ref.KNOWN_BY_CODE.get(item.code) or (ref.KNOWN_BY_ISIN.get(item.isin) if item.isin else None)
        if known:
            if known.code != item.code and item.code == item.isin:
                item.code = known.code
            item.name = item.name or known.name
            item.kind = item.kind or known.kind
            item.isin = item.isin or known.isin


def columns(p: ProductIn) -> dict[str, Any]:
    """Indexed columns of ``catalog.products`` derived from the card."""
    s = p.scenarios
    horizon = s.horizon_years or p.tenor_years
    if s.moderate_pa is None:
        moderate_compound = None
    elif s.method == "compound":
        moderate_compound = s.moderate_pa
    else:  # simple, or not stated (most passports annualize without compounding)
        moderate_compound = compound_from_simple(s.moderate_pa, horizon)
    return {
        "key": p.key,
        "isin": p.isin,
        "issuer_group": p.issuer_group,
        "issuer": p.issuer,
        "series": p.series,
        "name": p.name,
        "status": p.status,
        "placement_date": p.dates.placement,
        "maturity_date": p.dates.maturity,
        "tenor_years": p.tenor_years,
        "product_type": p.classification.product_type,
        "subtype": p.classification.subtype,
        "asset_class": p.underlying.asset_class,
        "underlying_codes": sorted({u.code for u in p.underlying.items}),
        "protection_type": p.protection.type,
        "protection_level": p.protection.level_pct,
        "investor_access": p.investor_access,
        "currency": p.pricing.currency,
        "legal_form": p.legal_form,
        "risk_rating": p.risk_rating,
        "target_yield_pa": p.income.target_yield_pa,
        "moderate_pa": s.moderate_pa,
        "moderate_compound_pa": moderate_compound,
        "coupon_pa": p.terms.coupon_pa,
        "issue_price_pct": p.pricing.issue_price_pct,
        "autocall": p.income.autocall,
        "issue_amount": p.volume.issue_amount,
        "placed_amount": p.volume.placed_amount,
        "tags": sorted({t.strip() for t in p.tags if t.strip()}),
        "search_text": search_text(p),
    }


def search_text(p: ProductIn) -> str:
    parts = [
        p.key, p.isin, p.issuer_group, p.issuer, p.series, p.name,
        ref.PRODUCT_TYPE_TITLES.get(p.classification.product_type), p.classification.subtype, p.classification.mechanics,
        ref.ASSET_CLASSES.get(p.underlying.asset_class), p.underlying.description,
        *(f"{u.code} {u.name or ''} {u.isin or ''}" for u in p.underlying.items),
        p.texts.description, p.income.description, " ".join(p.tags),
    ]
    return " ".join(x for x in parts if x).lower()


def flatten(d: dict[str, Any] | None, prefix: str = "") -> dict[str, Any]:
    """{"income": {"target_yield_pa": 13}} → {"income.target_yield_pa": 13}; lists stay whole."""
    out: dict[str, Any] = {}
    for k, v in (d or {}).items():
        path = f"{prefix}{k}"
        if isinstance(v, dict) and v:
            out.update(flatten(v, path + "."))
        else:
            out[path] = v
    return out


def card_diff(old: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, dict[str, Any]]:
    fo, fn = flatten(old), flatten(new)
    return {k: {"old": fo.get(k), "new": fn.get(k)} for k in sorted(set(fo) | set(fn)) if fo.get(k) != fn.get(k)}


def deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """``merge`` uploads: nested objects are merged, everything else (lists included) is replaced."""
    out = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def locate_key(raw: dict[str, Any]) -> str | None:
    """Key of the card an upload item refers to, before full validation (same rule as ``ProductIn``)."""
    if raw.get("key"):
        return str(raw["key"]).strip()
    if raw.get("isin"):
        return str(raw["isin"]).strip().upper()
    if raw.get("issuer_group") and raw.get("series"):
        return f"{str(raw['issuer_group']).strip()}|{str(raw['series']).strip()}"
    return None


def is_active(status: str, maturity: date | None, today: date) -> bool:
    return status in ("planned", "placing", "outstanding", "otc_active") and (maturity is None or maturity >= today)
