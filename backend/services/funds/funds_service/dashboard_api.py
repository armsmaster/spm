"""Market overview: where the money is (NAV by class and management company), where it goes (net flows),
what investors earned (returns with payouts, profit) and what they pay (TER) – for a period and by quarter.

Aggregates are computed in Python from the filtered set (thousands of funds at most): one query, any slicing.
Averages of returns are simple means over funds with data (as in the analysts' monitor), medians alongside.
"""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from spm_common.auth import Principal, require_viewer
from spm_common.db import get_session

from . import periods as per
from . import reference as ref
from .filters import FundFilters
from .funds_api import _check_period, available_periods, comparable_return, default_period
from .models import fund_periods, funds

router = APIRouter(tags=["dashboard"])

NAV_BUCKETS = [(0, 1000, "до 1 млрд"), (1000, 5000, "1–5 млрд"), (5000, 10000, "5–10 млрд"), (10000, 50000, "10–50 млрд"),
               (50000, 100000, "50–100 млрд"), (100000, float("inf"), "100 млрд и больше")]
TER_BUCKETS = [(0, 1, "до 1%"), (1, 2, "1–2%"), (2, 3, "2–3%"), (3, 4, "3–4%"), (4, 5, "4–5%"), (5, 100, "5% и выше")]
TOP_N = 10


def _r(x: float | None, nd: int = 4) -> float | None:
    return None if x is None else round(x, nd)


def _median(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 4) if xs else None


def _mean(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(statistics.fmean(xs), 4) if xs else None


def _sum(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(sum(xs), 4) if xs else None


def _box(xs) -> dict[str, Any] | None:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    if len(xs) == 1:
        q1 = q3 = xs[0]
    else:
        q = statistics.quantiles(xs, n=4, method="inclusive")
        q1, q3 = q[0], q[2]
    return {"n": len(xs), "min": _r(xs[0]), "q1": _r(q1), "median": _r(statistics.median(xs)), "q3": _r(q3),
            "max": _r(xs[-1]), "mean": _r(statistics.fmean(xs))}


def _bucket(value: float | None, buckets) -> str | None:
    if value is None:
        return None
    for lo, hi, label in buckets:
        if lo <= value < hi:
            return label
    return buckets[-1][2]


def _class_order(codes) -> list[str]:
    return sorted(set(codes), key=lambda c: ref.ASSET_CLASS_ORDER.index(c) if c in ref.ASSET_CLASS_ORDER else 99)


def load(session: Session, f: FundFilters) -> tuple[list[dict[str, Any]], dict[Any, dict[str, dict[str, Any]]]]:
    """Filtered funds and all their period rows ({fund_id: {code: row}})."""
    c = funds.c
    rows = [
        dict(r) for r in session.execute(
            select(
                c.id, c.name, c.management_company, c.fund_type, c.asset_class, c.management_style, c.payout_policy,
                c.investor_access, c.as_of, c.nav_mln, c.nav_rank, c.ter_pct, c.management_fee_pct,
                c.data["distributions"].label("distributions"),
            ).where(*f.conditions())
        ).mappings()
    ]
    ids = [r["id"] for r in rows]
    by_fund: dict[Any, dict[str, dict[str, Any]]] = defaultdict(dict)
    metrics = [comparable_return(fund_periods) if c.name == "return_total_pct" else c for c in fund_periods.c]
    figures = select(*metrics).select_from(fund_periods.join(funds))
    for i in range(0, len(ids), 1000):
        for p in session.execute(figures.where(fund_periods.c.fund_id.in_(ids[i:i + 1000]))).mappings():
            by_fund[p["fund_id"]][p["code"]] = dict(p)
    return rows, by_fund


def _bounds(code: str, info: dict[str, Any] | None) -> tuple[date | None, date | None, bool]:
    """(start, end, start_exclusive) of a period for counting payouts by record date."""
    if info and info.get("start") and info.get("end"):
        return info["start"], info["end"], True  # start is the ranking date the period is measured from
    p = per.parse(code)
    if p and p.calendar_start:
        return p.calendar_start, (info or {}).get("end") or p.calendar_end, False
    return None, None, False


def _payouts_in(distributions: dict[str, Any] | None, start: date | None, end: date | None, exclusive: bool) -> float | None:
    if not distributions or start is None or end is None:
        return None
    total, found = 0.0, False
    for key, d in distributions.items():
        if not isinstance(d, dict) or d.get("amount_mln") is None:
            continue
        rd = date.fromisoformat(key.split("#")[0])
        if (start < rd if exclusive else start <= rd) and rd <= end:
            total += d["amount_mln"]
            found = True
    return total if found else 0.0


def _fund_point(r: dict[str, Any], p: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "id": r["id"], "name": r["name"], "management_company": r["management_company"], "asset_class": r["asset_class"],
        "nav_mln": _r(r["nav_mln"], 2), "ter_pct": r["ter_pct"], "payout_policy": r["payout_policy"],
        "return_total_pct": (p or {}).get("return_total_pct"), "return_unit_pct": (p or {}).get("return_unit_pct"),
        "flow_mln": _r((p or {}).get("flow_mln"), 2), "profit_mln": _r((p or {}).get("profit_mln"), 2),
    }


def _group_stats(items: list[dict[str, Any]], code: str, by_fund, total_nav: float) -> dict[str, Any]:
    ps = [by_fund.get(r["id"], {}).get(code) or {} for r in items]
    nav = _sum(r["nav_mln"] for r in items) or 0.0
    returns = [p.get("return_total_pct") for p in ps]
    return {
        "funds": len(items),
        "nav_mln": _r(nav, 2),
        "nav_share_pct": _r(nav / total_nav * 100, 2) if total_nav else None,
        "flow_mln": _r(_sum(p.get("flow_mln") for p in ps), 2),
        "profit_mln": _r(_sum(p.get("profit_mln") for p in ps), 2),
        "avg_return_total_pct": _mean(returns),
        "median_return_total_pct": _median(returns),
        "with_return": sum(1 for x in returns if x is not None),
        "avg_ter_pct": _mean(r["ter_pct"] for r in items),
        "median_ter_pct": _median(r["ter_pct"] for r in items),
        "inflow_funds": sum(1 for p in ps if (p.get("flow_mln") or 0) > 0),
        "outflow_funds": sum(1 for p in ps if (p.get("flow_mln") or 0) < 0),
    }


def _series(codes: list[str], rows, by_fund, classes: list[str], field: str, how: str) -> list[dict[str, Any]]:
    out = []
    for cls in classes:
        values = []
        for code in codes:
            xs = [by_fund.get(r["id"], {}).get(code, {}).get(field) for r in rows if r["asset_class"] == cls]
            values.append(_r(_sum(xs), 2) if how == "sum" else _median(xs))
        out.append({"code": cls, "title": ref.ASSET_CLASSES.get(cls, cls), "values": values})
    return out


@router.get("/dashboard", summary="Обзор рынка: СЧА, притоки, доходность, прибыль и расходы фондов – за период и по кварталам")
def dashboard(
    f: FundFilters = Depends(),
    period: str | None = Query(None, description="Код периода: 12M, 2026, 2025, 2026-Q3 …; по умолчанию 12M"),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    available = available_periods(session, f.conditions())
    info_by_code = {p["code"]: p for p in available}
    code = _check_period(period) or default_period(available)
    rows, by_fund = load(session, f)
    pinfo = info_by_code.get(code) if code else None

    def P(r):
        return by_fund.get(r["id"], {}).get(code) if code else None

    total_nav = _sum(r["nav_mln"] for r in rows) or 0.0
    as_of_counts = Counter(r["as_of"] for r in rows if r["as_of"])
    classes = _class_order(r["asset_class"] for r in rows)
    companies = Counter()
    for r in rows:
        companies[r["management_company"]] += r["nav_mln"] or 0
    top3 = [name for name, _ in companies.most_common(3)]
    start, end, excl = _bounds(code, pinfo) if code else (None, None, False)
    payouts = [_payouts_in(r["distributions"], start, end, excl) for r in rows if r["payout_policy"] not in ("none", "undisclosed")]
    period_rows = [(r, P(r) or {}) for r in rows]
    returns = [p.get("return_total_pct") for _, p in period_rows]

    kpi = {
        "funds": len(rows),
        "companies": len(companies),
        "nav_mln": _r(total_nav, 2),
        **{k: v for k, v in _group_stats(rows, code, by_fund, total_nav).items() if k not in ("funds", "nav_mln", "nav_share_pct")},
        "negative_return_funds": sum(1 for x in returns if x is not None and x < 0),
        "payout_funds": sum(1 for r in rows if r["payout_policy"] not in ("none", "undisclosed")),
        "payouts_mln": _r(_sum(payouts), 2),
        "top3": top3,
        "top3_share_pct": _r(sum(companies[c] for c in top3) / total_nav * 100, 2) if total_nav else None,
    }

    by_class = [
        {"code": cls, "title": ref.ASSET_CLASSES.get(cls, cls), **_group_stats([r for r in rows if r["asset_class"] == cls], code, by_fund, total_nav)}
        for cls in classes
    ]
    by_company = []
    for name, _nav in companies.most_common():
        items = [r for r in rows if r["management_company"] == name]
        by_company.append({
            "company": name, **_group_stats(items, code, by_fund, total_nav),
            "classes": {cls: _r(_sum(r["nav_mln"] for r in items if r["asset_class"] == cls), 2) for cls in classes
                        if any(r["asset_class"] == cls for r in items)},
        })

    # ---- quarters and years (history of the current sample)
    quarter_codes = [p["code"] for p in available if p["kind"] == "quarter"]
    year_codes = [p["code"] for p in available if p["kind"] == "year"]

    def history(codes: list[str]) -> dict[str, Any]:
        return {
            "codes": codes,
            "titles": [info_by_code[c]["title"] for c in codes],
            "nav_by_class": _series(codes, rows, by_fund, classes, "nav_end_mln", "sum"),
            "flow_by_class": _series(codes, rows, by_fund, classes, "flow_mln", "sum"),
            "median_return_by_class": _series(codes, rows, by_fund, classes, "return_total_pct", "median"),
            "flow_total": [_r(_sum(by_fund.get(r["id"], {}).get(c, {}).get("flow_mln") for r in rows), 2) for c in codes],
            "nav_total": [_r(_sum(by_fund.get(r["id"], {}).get(c, {}).get("nav_end_mln") for r in rows), 2) for c in codes],
            "funds_with_data": [sum(1 for r in rows if c in by_fund.get(r["id"], {})) for c in codes],
            "payouts_mln": [
                _r(_sum(_payouts_in(r["distributions"], *_bounds(c, info_by_code.get(c))) for r in rows
                        if r["payout_policy"] not in ("none", "undisclosed")), 2)
                for c in codes
            ],
        }

    # ---- funds for the period
    with_flow = [(r, p) for r, p in period_rows if p.get("flow_mln") is not None]
    with_ret = [(r, p) for r, p in period_rows if p.get("return_total_pct") is not None]
    top_inflows = sorted(with_flow, key=lambda rp: -rp[1]["flow_mln"])[:TOP_N]
    top_outflows = [rp for rp in sorted(with_flow, key=lambda rp: rp[1]["flow_mln"]) if rp[1]["flow_mln"] < 0][:TOP_N]
    best = sorted(with_ret, key=lambda rp: -rp[1]["return_total_pct"])[:TOP_N]
    worst = sorted(with_ret, key=lambda rp: rp[1]["return_total_pct"])[:TOP_N]

    nav_buckets = Counter(_bucket(r["nav_mln"], NAV_BUCKETS) for r in rows if r["nav_mln"] is not None)
    nav_bucket_sum = defaultdict(float)
    for r in rows:
        if r["nav_mln"] is not None:
            nav_bucket_sum[_bucket(r["nav_mln"], NAV_BUCKETS)] += r["nav_mln"]
    ter_dist = Counter(_bucket(r["ter_pct"], TER_BUCKETS) for r in rows if r["ter_pct"] is not None)

    def dist(key: str, classifier: str) -> list[dict[str, Any]]:
        cnt = Counter(r[key] for r in rows)
        navs = defaultdict(float)
        for r in rows:
            navs[r[key]] += r["nav_mln"] or 0
        return [{"value": v, "title": ref.CLASSIFIERS[classifier].get(v, v) if v else "Не указано", "count": n,
                 "nav_mln": _r(navs[v], 2)} for v, n in cnt.most_common()]

    return jsonable_encoder({
        "as_of": max(as_of_counts) if as_of_counts else None,
        "as_of_counts": [{"date": d, "funds": n} for d, n in sorted(as_of_counts.items(), reverse=True)],
        "period": {**pinfo, "code": code} if pinfo else ({"code": code, "title": per.title(code)} if code else None),
        "periods": available,
        "kpi": kpi,
        "by_class": by_class,
        "by_company": by_company,
        "quarters": history(quarter_codes),
        "years": history(year_codes),
        "scatter": [
            {**_fund_point(r, p)} for r, p in period_rows if r["ter_pct"] is not None and p.get("return_total_pct") is not None
        ],
        "return_box_by_class": [
            {"code": cls, "title": ref.ASSET_CLASSES.get(cls, cls),
             "box": _box((P(r) or {}).get("return_total_pct") for r in rows if r["asset_class"] == cls)}
            for cls in classes
        ],
        "ter_box_by_class": [
            {"code": cls, "title": ref.ASSET_CLASSES.get(cls, cls), "box": _box(r["ter_pct"] for r in rows if r["asset_class"] == cls)}
            for cls in classes
        ],
        "top_inflows": [_fund_point(r, p) for r, p in top_inflows],
        "top_outflows": [_fund_point(r, p) for r, p in top_outflows],
        "best": [_fund_point(r, p) for r, p in best],
        "worst": [_fund_point(r, p) for r, p in worst],
        "nav_buckets": [{"bucket": b[2], "count": nav_buckets.get(b[2], 0), "nav_mln": _r(nav_bucket_sum.get(b[2], 0), 2)}
                        for b in NAV_BUCKETS if nav_buckets.get(b[2])],
        "ter_buckets": [{"bucket": b[2], "count": ter_dist.get(b[2], 0)} for b in TER_BUCKETS],
        "fund_type": dist("fund_type", "fund_type"),
        "management_style": dist("management_style", "management_style"),
        "payout_policy": dist("payout_policy", "payout_policy"),
    })


@router.get("/companies", summary="Управляющие компании: фонды, СЧА, притоки, прибыль, доходность и расходы")
def companies(
    f: FundFilters = Depends(),
    period: str | None = Query(None, description="Код периода показателей; по умолчанию 12M"),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    available = available_periods(session, f.conditions())
    code = _check_period(period) or default_period(available)
    rows, by_fund = load(session, f)
    total_nav = _sum(r["nav_mln"] for r in rows) or 0.0
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[r["management_company"]].append(r)
    out = []
    for name, items in groups.items():
        stats = _group_stats(items, code, by_fund, total_nav)
        items_sorted = sorted(items, key=lambda r: -(r["nav_mln"] or 0))
        out.append({
            "company": name, **stats,
            "classes": [
                {"code": cls, "title": ref.ASSET_CLASSES.get(cls, cls), "funds": sum(1 for r in items if r["asset_class"] == cls),
                 "nav_mln": _r(_sum(r["nav_mln"] for r in items if r["asset_class"] == cls), 2)}
                for cls in _class_order(r["asset_class"] for r in items)
            ],
            "payout_funds": sum(1 for r in items if r["payout_policy"] not in ("none", "undisclosed")),
            "largest": [_fund_point(r, by_fund.get(r["id"], {}).get(code)) for r in items_sorted[:5]],
            "funds_list": [_fund_point(r, by_fund.get(r["id"], {}).get(code)) for r in items_sorted],
        })
    out.sort(key=lambda x: -(x["nav_mln"] or 0))
    period_info = next((p for p in available if p["code"] == code), None)
    return jsonable_encoder({"period": period_info or ({"code": code} if code else None), "periods": available,
                             "total_nav_mln": _r(total_nav, 2), "items": out})


@router.get("/reference", summary="Справочники: типы фондов, классы активов, выплаты, методика")
def reference_data(_: Principal = Depends(require_viewer)):
    return ref.reference_payload()
