"""Market overview: what competitors issue, at what yields, on which underlyings — and trends over time.

Aggregates are computed in Python from the filtered set (thousands of rows at most): one query, any slicing.
"""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from spm_common.auth import Principal, require_viewer
from spm_common.db import get_session

from . import reference as ref
from .filters import ProductFilters, latest_valuation_cols
from .models import products
from .normalize import is_active

router = APIRouter(tags=["dashboard"])

TENOR_BUCKETS = [(0, 0.5, "до 6 мес."), (0.5, 1, "6–12 мес."), (1, 2, "1–2 года"), (2, 3, "2–3 года"),
                 (3, 5, "3–5 лет"), (5, 100, "5+ лет")]
YIELD_BUCKETS = [(0, 10, "< 10%"), (10, 15, "10–15%"), (15, 20, "15–20%"), (20, 25, "20–25%"), (25, 30, "25–30%"),
                 (30, 1000, "30%+")]


def _median(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def _box(xs: list[float]) -> dict[str, Any] | None:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    if len(xs) == 1:
        q1 = q3 = xs[0]
    else:
        q = statistics.quantiles(xs, n=4, method="inclusive")
        q1, q3 = q[0], q[2]
    return {"n": len(xs), "min": round(xs[0], 2), "q1": round(q1, 2), "median": round(statistics.median(xs), 2),
            "q3": round(q3, 2), "max": round(xs[-1], 2), "mean": round(statistics.fmean(xs), 2)}


def _bucket(value: float | None, buckets) -> str | None:
    if value is None:
        return None
    for lo, hi, label in buckets:
        if lo <= value < hi:
            return label
    return buckets[-1][2]


def _month(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


MIN_TREND_MONTHS = 6


def _months_back(today: date, n: int) -> list[str]:
    out, y, m = [], today.year, today.month
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out[::-1]


def _label(r: dict[str, Any]) -> str:
    return f"{r['issuer_group']} {r['name'] or r['series']}"


@router.get("/dashboard", summary="Сводка по рынку: виды продуктов, доходности, базовые активы, тренды")
def dashboard(
    f: ProductFilters = Depends(),
    months: int = Query(18, ge=3, le=60, description="Глубина помесячных трендов"),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    today = date.today()
    c = products.c
    rows = [
        dict(r) for r in session.execute(
            select(
                c.id, c.issuer_group, c.series, c.name, c.isin, c.status, c.placement_date, c.maturity_date,
                c.tenor_years, c.product_type, c.asset_class, c.underlying_codes, c.protection_type, c.protection_level,
                c.investor_access, c.currency, c.risk_rating, c.target_yield_pa, c.moderate_pa, c.moderate_compound_pa,
                c.issue_price_pct, c.autocall, c.placed_amount, c.created_at, c.data["underlying"]["items"].label("und_items"),
                *latest_valuation_cols(),
            ).where(*f.conditions(today))
        ).mappings()
    ]
    for r in rows:
        r["active"] = is_active(r["status"], r["maturity_date"], today)

    active = [r for r in rows if r["active"]]
    since_30 = today - timedelta(days=30)
    issuers = sorted({r["issuer_group"] for r in rows})
    type_order = [t["code"] for t in ref.PRODUCT_TYPES]

    # ---- KPIs
    kpi = {
        "total": len(rows),
        "active": len(active),
        "new_30d": sum(1 for r in rows if r["placement_date"] and since_30 <= r["placement_date"] <= today),
        "planned": sum(1 for r in rows if r["status"] == "planned"),
        "issuers": len(issuers),
        "median_yield_active": _median([r["target_yield_pa"] for r in active]),
        "median_tenor_active": _median([r["tenor_years"] for r in active]),
        "full_protection_share": round(sum(1 for r in active if r["protection_type"] == "full") / len(active) * 100, 1)
        if active else None,
        "qualified_share": round(sum(1 for r in active if r["investor_access"] == "qualified") / len(active) * 100, 1)
        if active else None,
        "median_margin_pa": _median([r["last_margin_pa"] for r in rows]),
        "valued": sum(1 for r in rows if r["last_margin_pct"] is not None),
    }

    # ---- product types
    by_type = []
    for code in type_order:
        items = [r for r in rows if r["product_type"] == code]
        if not items:
            continue
        act = [r for r in items if r["active"]]
        by_type.append({
            "code": code, "title": ref.PRODUCT_TYPE_TITLES[code], "short": ref.PRODUCT_TYPE_SHORT[code],
            "count": len(items), "active": len(act), "share": round(len(items) / len(rows) * 100, 1),
            "median_yield": _median([r["target_yield_pa"] for r in items]),
            "median_tenor": _median([r["tenor_years"] for r in items]),
            "issuers": dict(Counter(r["issuer_group"] for r in items)),
        })

    # issuer × type matrix (what each competitor focuses on)
    matrix = [[sum(1 for r in rows if r["issuer_group"] == g and r["product_type"] == t) for t in type_order] for g in issuers]
    used_types = [i for i, _ in enumerate(type_order) if any(row[i] for row in matrix)]
    issuer_type = {
        "issuers": issuers,
        "types": [{"code": type_order[i], "short": ref.PRODUCT_TYPE_SHORT[type_order[i]]} for i in used_types],
        "matrix": [[row[i] for i in used_types] for row in matrix],
    }

    # ---- monthly trends (by placement date)
    month_keys = _months_back(today, months)
    dated = [r for r in rows if r["placement_date"] and month_keys[0] <= _month(r["placement_date"]) <= month_keys[-1]]
    # leading months without placements carry no information: start the axis at the first issue,
    # but keep at least MIN_TREND_MONTHS so a fresh catalogue still reads as a timeline
    if dated:
        first = min(_month(r["placement_date"]) for r in dated)
        month_keys = month_keys[min(month_keys.index(first), max(len(month_keys) - MIN_TREND_MONTHS, 0)):]
    per_month_type: dict[str, Counter] = defaultdict(Counter)
    per_month_issuer: dict[str, Counter] = defaultdict(Counter)
    per_month_yield: dict[str, list[float]] = defaultdict(list)
    per_month_yield_type: dict[tuple[str, str], list[float]] = defaultdict(list)
    for r in dated:
        m = _month(r["placement_date"])
        per_month_type[m][r["product_type"]] += 1
        per_month_issuer[m][r["issuer_group"]] += 1
        if r["target_yield_pa"] is not None:
            per_month_yield[m].append(r["target_yield_pa"])
            per_month_yield_type[(m, r["product_type"])].append(r["target_yield_pa"])
    trend_types = [t for t in type_order if any(per_month_type[m][t] for m in month_keys)]
    trend = {
        "months": month_keys,
        "by_type": [
            {"code": t, "short": ref.PRODUCT_TYPE_SHORT[t], "counts": [per_month_type[m][t] for m in month_keys]}
            for t in trend_types
        ],
        "by_issuer": [{"issuer": g, "counts": [per_month_issuer[m][g] for m in month_keys]} for g in issuers],
        "median_yield": [_median(per_month_yield[m]) for m in month_keys],
        "median_yield_by_type": [
            {"code": t, "short": ref.PRODUCT_TYPE_SHORT[t], "values": [_median(per_month_yield_type[(m, t)]) for m in month_keys]}
            for t in trend_types
        ],
        "undated": sum(1 for r in rows if not r["placement_date"]),
    }

    # ---- yields
    yield_by_type = [
        {"code": t, "short": ref.PRODUCT_TYPE_SHORT[t], "box": _box([r["target_yield_pa"] for r in rows if r["product_type"] == t])}
        for t in type_order
    ]
    yield_by_type = [x for x in yield_by_type if x["box"]]
    yield_by_issuer = [
        {"issuer": g, "box": _box([r["target_yield_pa"] for r in rows if r["issuer_group"] == g])} for g in issuers
    ]
    yield_by_issuer = [x for x in yield_by_issuer if x["box"]]
    scatter = [
        {
            "id": r["id"], "label": _label(r), "issuer_group": r["issuer_group"], "product_type": r["product_type"],
            "tenor": r["tenor_years"], "yield": r["target_yield_pa"], "protection": r["protection_type"],
            "active": r["active"],
        }
        for r in rows if r["tenor_years"] is not None and r["target_yield_pa"] is not None
    ]
    yield_distribution = Counter(_bucket(r["target_yield_pa"], YIELD_BUCKETS) for r in rows if r["target_yield_pa"] is not None)

    # ---- underlyings
    asset_classes = Counter(r["asset_class"] for r in rows)
    und_counter: Counter = Counter()
    und_issuers: dict[str, set] = defaultdict(set)
    und_yields: dict[str, list[float]] = defaultdict(list)
    und_names: dict[str, str] = {}
    for r in rows:
        for item in r["und_items"] or []:
            code = item.get("code")
            if code and item.get("name"):
                und_names.setdefault(code, item["name"])
        for code in r["underlying_codes"] or []:
            und_counter[code] += 1
            und_issuers[code].add(r["issuer_group"])
            if r["target_yield_pa"] is not None:
                und_yields[code].append(r["target_yield_pa"])
    top_underlyings = []
    for code, n in und_counter.most_common(25):
        known = ref.KNOWN_BY_CODE.get(code)
        top_underlyings.append({
            "code": code, "name": und_names.get(code) or (known.name if known else code),
            "kind": known.kind if known else None, "count": n, "issuers": sorted(und_issuers[code]),
            "median_yield": _median(und_yields[code]),
        })

    # ---- structure
    def dist(key: str, classifier: str | None = None, items: list[dict] | None = None) -> list[dict[str, Any]]:
        cnt = Counter(r[key] for r in (items if items is not None else rows))
        out = []
        for value, n in cnt.most_common():
            title = ref.CLASSIFIERS[classifier].get(value, value) if classifier and value else value
            out.append({"value": value, "title": title if title is not None else "не указано", "count": n})
        return out

    tenor_dist = Counter(_bucket(r["tenor_years"], TENOR_BUCKETS) for r in rows if r["tenor_years"] is not None)
    margins_by_issuer = [
        {"issuer": g, "median_margin_pa": _median([r["last_margin_pa"] for r in rows if r["issuer_group"] == g]),
         "median_margin_pct": _median([r["last_margin_pct"] for r in rows if r["issuer_group"] == g]),
         "valued": sum(1 for r in rows if r["issuer_group"] == g and r["last_margin_pct"] is not None)}
        for g in issuers
    ]
    latest = sorted(
        rows, key=lambda r: (r["placement_date"] or date.min, r["created_at"]), reverse=True
    )[:12]

    return jsonable_encoder({
        "as_of": today,
        "kpi": kpi,
        "by_type": by_type,
        "issuer_type": issuer_type,
        "trend": trend,
        "yield_by_type": yield_by_type,
        "yield_by_issuer": yield_by_issuer,
        "yield_scatter": scatter,
        "yield_distribution": [{"bucket": b[2], "count": yield_distribution.get(b[2], 0)} for b in YIELD_BUCKETS],
        "asset_classes": [
            {"value": k, "title": ref.ASSET_CLASSES.get(k, k), "count": n} for k, n in asset_classes.most_common()
        ],
        "top_underlyings": top_underlyings,
        "protection": dist("protection_type", "protection_type"),
        "access": dist("investor_access", "investor_access"),
        "currency": dist("currency"),
        "status": dist("status", "status"),
        "risk": [{"value": k, "count": n} for k, n in sorted(Counter(r["risk_rating"] for r in rows).items(),
                                                            key=lambda kv: (kv[0] is None, kv[0] or 0))],
        "tenor": [{"bucket": b[2], "count": tenor_dist.get(b[2], 0)} for b in TENOR_BUCKETS],
        "margins_by_issuer": margins_by_issuer,
        "latest": [
            {"id": r["id"], "label": _label(r), "issuer_group": r["issuer_group"], "series": r["series"], "name": r["name"],
             "product_type": r["product_type"], "placement_date": r["placement_date"], "tenor": r["tenor_years"],
             "yield": r["target_yield_pa"], "protection": r["protection_type"], "status": r["status"],
             "underlying_codes": r["underlying_codes"]}
            for r in latest
        ],
    })


@router.get("/underlyings", summary="Базовые активы: в скольких продуктах, у каких эмитентов, с какой доходностью")
def underlyings(f: ProductFilters = Depends(), session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    today = date.today()
    c = products.c
    rows = session.execute(
        select(c.issuer_group, c.status, c.maturity_date, c.product_type, c.asset_class, c.underlying_codes,
               c.target_yield_pa, c.placement_date, c.data["underlying"]["items"].label("items"))
        .where(*f.conditions(today))
    ).mappings().all()
    acc: dict[str, dict[str, Any]] = {}
    for r in rows:
        active = is_active(r["status"], r["maturity_date"], today)
        names = {i.get("code"): i for i in (r["items"] or []) if isinstance(i, dict)}
        for code in r["underlying_codes"] or []:
            known = ref.KNOWN_BY_CODE.get(code)
            item = names.get(code) or {}
            a = acc.setdefault(code, {
                "code": code, "name": item.get("name") or (known.name if known else code),
                "kind": item.get("kind") or (known.kind if known else None),
                "isin": item.get("isin") or (known.isin if known else None),
                "count": 0, "active": 0, "issuers": Counter(), "types": Counter(), "asset_classes": Counter(),
                "yields": [], "last_placement": None,
            })
            a["count"] += 1
            a["active"] += int(active)
            a["issuers"][r["issuer_group"]] += 1
            a["types"][r["product_type"]] += 1
            a["asset_classes"][r["asset_class"]] += 1
            if r["target_yield_pa"] is not None:
                a["yields"].append(r["target_yield_pa"])
            if r["placement_date"] and (a["last_placement"] is None or r["placement_date"] > a["last_placement"]):
                a["last_placement"] = r["placement_date"]
    out = []
    for a in acc.values():
        ys = a.pop("yields")
        out.append({
            **a, "issuers": dict(a["issuers"]), "types": dict(a["types"]), "asset_classes": dict(a["asset_classes"]),
            "median_yield": _median(ys), "max_yield": round(max(ys), 2) if ys else None,
            "kind_title": ref.UNDERLYING_KINDS.get(a["kind"]) if a["kind"] else None,
        })
    out.sort(key=lambda x: (-x["count"], x["code"]))
    return jsonable_encoder(out)


@router.get("/reference", summary="Справочники: виды продуктов, классы активов, статусы и др.")
def reference_data(_: Principal = Depends(require_viewer)):
    return {
        **ref.reference_payload(),
        "known_underlyings": [
            {"code": u.code, "name": u.name, "kind": u.kind, "isin": u.isin} for u in ref.KNOWN_BY_CODE.values()
        ],
    }
