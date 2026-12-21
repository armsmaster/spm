"""From a validated card (``FundIn``) to the stored JSON, the derived columns and the period rows."""
from __future__ import annotations

import re
from typing import Any

from . import periods as per
from spm_common.cards import card_diff, card_json, deep_merge

from . import reference as ref
from .schemas import FundIn

# Fields the UI edits (analyst opinion, tags): an ``upsert`` keeps them when the upload omits them.
UI_OWNED_FIELDS = ("analyst", "tags")

_DASHES = re.compile(r"\s*[‐‑‒–—―−-]+\s*")
_QUOTES = re.compile(r"[«»\"'„“”‚‘’`]")


def name_key(company: str | None, name: str | None) -> str:
    """Normalized «УК|название»: case, «ё», dashes, quotes and spaces do not matter."""

    def norm(s: str | None) -> str:
        s = (s or "").lower().replace("ё", "е")
        s = _QUOTES.sub("", s)
        s = _DASHES.sub("-", s)
        return re.sub(r"\s+", " ", s).strip()

    return f"{norm(company)}|{norm(name)}"


def payout_policy(f: FundIn) -> str:
    return f.payouts.policy or "undisclosed"


def effective_total(f: FundIn, unit: float | None, total: float | None) -> float | None:
    """Return with payouts: as given; for a fund without payouts it equals the unit return by definition."""
    if total is not None:
        return total
    if unit is not None and payout_policy(f) == "none":
        return unit
    return None


def columns(f: FundIn) -> dict[str, Any]:
    """Indexed columns of ``funds.funds`` derived from the card."""
    c, fees, s = f.classification, f.fees, f.snapshot
    return {
        "key": f.key,
        "name": f.name,
        "name_key": name_key(f.management_company, f.name),
        "management_company": f.management_company,
        "fund_type": f.fund_type,
        "status": f.status,
        "investor_access": f.investor_access,
        "asset_class": c.asset_class,
        "management_style": c.management_style,
        "specialization": c.specialization,
        "geography": c.geography,
        "payout_policy": payout_policy(f),
        "isin": f.isin,
        "ticker": f.ticker,
        "reg_number": f.reg_number,
        "investfunds_id": f.investfunds_id,
        "inception_date": f.inception_date,
        "currency": f.currency,
        "as_of": s.as_of,
        "nav_mln": s.nav_mln,
        "nav_rank": s.nav_rank,
        "unit_price": s.unit_price,
        "management_fee_pct": fees.management_pct,
        "infrastructure_fee_pct": fees.infrastructure_pct,
        "other_fee_pct": fees.other_pct,
        "ter_pct": fees.ter_pct,
        "uk_link_status": f.quality.uk_link_status,
        "tags": sorted({t.strip() for t in f.tags if t.strip()}),
        "search_text": search_text(f),
    }


def period_rows(f: FundIn) -> list[dict[str, Any]]:
    """Rows of ``funds.fund_periods`` (without ``fund_id``)."""
    rows = []
    for code, p in f.periods.items():
        parsed = per.parse(code)
        if parsed is None:
            continue
        rows.append({
            "code": code,
            "kind": parsed.kind,
            "year": parsed.year,
            "quarter": parsed.quarter,
            "months": parsed.months,
            "start_date": p.start,
            "end_date": p.end,
            "partial": bool(p.partial),
            "nav_start_mln": p.nav_start_mln,
            "nav_end_mln": p.nav_end_mln,
            "flow_mln": p.flow_mln,
            "return_unit_pct": p.return_unit_pct,
            "payouts_pct": p.payouts_pct,
            "return_total_pct": effective_total(f, p.return_unit_pct, p.return_total_pct),
            "payouts_mln": p.payouts_mln,
            "profit_mln": p.profit_mln,
        })
    return rows


def search_text(f: FundIn) -> str:
    parts = [
        f.key, f.name, f.management_company, f.management_company_full, f.isin, f.ticker, f.reg_number,
        ref.FUND_TYPES.get(f.fund_type), ref.ASSET_CLASSES.get(f.classification.asset_class),
        f.classification.specialization, f.classification.strategy, f.classification.benchmark,
        f.payouts.description, f.texts.description, " ".join(f.tags),
    ]
    return " ".join(x for x in parts if x).lower().replace("ё", "е")


def locate_key(raw: dict[str, Any]) -> str | None:
    """Key of the card an upload item refers to, before full validation (same rule as ``FundIn``)."""
    if raw.get("key"):
        return str(raw["key"]).strip()
    if raw.get("investfunds_id"):
        try:
            return f"investfunds:{int(raw['investfunds_id'])}"
        except (TypeError, ValueError):
            return None
    if raw.get("reg_number"):
        return f"reg:{str(raw['reg_number']).strip()}"
    if raw.get("management_company") and raw.get("name"):
        return f"{str(raw['management_company']).strip()}|{str(raw['name']).strip()}"
    return None
