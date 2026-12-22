"""Fund catalog: list with filters and a period, facets, fund card, history, analyst notes, Excel export."""
from __future__ import annotations

import math
import statistics
import uuid
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, asc, case, desc, func, insert, nulls_last, select, update
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal, require_operator, require_viewer
from spm_common.db import get_session
from spm_common.errors import AppError, NotFound

from . import periods as per
from .export_xlsx import funds_workbook
from .filters import FundFilters, document_count_col
from .importer import replace_periods
from .models import documents, fund_periods, fund_revisions, funds, imports
from .normalize import card_diff, card_json, columns
from .schemas import FundIn, FundListItem, FundPage, PeriodMetrics

router = APIRouter(tags=["funds"])
audit = AuditLog("funds")

LIST_COLUMNS = [
    funds.c.id, funds.c.key, funds.c.name, funds.c.management_company, funds.c.fund_type, funds.c.status,
    funds.c.investor_access, funds.c.asset_class, funds.c.management_style, funds.c.specialization,
    funds.c.payout_policy, funds.c.isin, funds.c.ticker, funds.c.investfunds_id, funds.c.as_of, funds.c.nav_mln,
    funds.c.nav_rank, funds.c.management_fee_pct, funds.c.ter_pct, funds.c.uk_link_status, funds.c.tags,
    funds.c.created_at, funds.c.updated_at,
]
PERIOD_FIELDS = [
    "start_date", "end_date", "partial", "nav_start_mln", "nav_end_mln", "flow_mln", "return_unit_pct",
    "payouts_pct", "return_total_pct", "payouts_mln", "profit_mln",
]
FUND_SORTS = {
    "name": funds.c.name,
    "management_company": funds.c.management_company,
    "asset_class": funds.c.asset_class,
    "nav_mln": funds.c.nav_mln,
    "nav_rank": funds.c.nav_rank,
    "ter_pct": funds.c.ter_pct,
    "management_fee_pct": funds.c.management_fee_pct,
    "updated_at": funds.c.updated_at,
    "created_at": funds.c.created_at,
}
PERIOD_SORTS = ("return_total_pct", "return_unit_pct", "flow_mln", "profit_mln", "payouts_pct", "payouts_mln",
                "nav_end_mln", "nav_start_mln")


# ----------------------------------------------------------------- periods
def _from_first_price(p):
    return funds.c.data["periods"][p.c.code]["from_first_price"].as_boolean()


def comparable_return(p):
    """Keep YTD figures, exclude only returns measured from a later first valuation."""
    return case((_from_first_price(p).is_not(True), p.c.return_total_pct)).label("return_total_pct")


def available_periods(session: Session, conds: list | None = None) -> list[dict[str, Any]]:
    """Period codes with figures, how many funds have them and their dates (for the period selector)."""
    q = (
        select(
            fund_periods.c.code, fund_periods.c.kind, func.count().label("count"),
            func.max(fund_periods.c.end_date).label("end"), func.min(fund_periods.c.start_date).label("start"),
            func.bool_or(fund_periods.c.partial).filter(_from_first_price(fund_periods).is_not(True)).label("partial"),
            func.count(comparable_return(fund_periods)).label("with_return"),
            func.count(fund_periods.c.flow_mln).label("with_flow"),
        )
        .select_from(fund_periods.join(funds, funds.c.id == fund_periods.c.fund_id))
        .where(*(conds or [funds.c.deleted_at.is_(None)]))
        .group_by(fund_periods.c.code, fund_periods.c.kind)
    )
    out = []
    for r in session.execute(q).mappings():
        out.append({
            "code": r["code"], "kind": r["kind"], "count": r["count"], "start": r["start"], "end": r["end"],
            "partial": bool(r["partial"]), "with_return": r["with_return"], "with_flow": r["with_flow"],
            "title": per.title(r["code"], partial=bool(r["partial"]), end=r["end"]),
        })
    out.sort(key=lambda x: per.sort_key(x["code"]))
    return out


def default_period(available: list[dict[str, Any]]) -> str | None:
    """12 months if the data has them, otherwise the latest calendar year, quarter or any period."""
    codes = [p["code"] for p in available]
    if "12M" in codes:
        return "12M"
    for kind in ("year", "quarter"):
        of_kind = [p["code"] for p in available if p["kind"] == kind]
        if of_kind:
            return of_kind[-1]
    return codes[-1] if codes else None


def _check_period(code: str | None) -> str | None:
    if code is None:
        return None
    norm = per.normalize(code)
    if norm is None:
        raise AppError(f"Неизвестный код периода «{code}»: например, 2025, 2026-Q3, 12M")
    return norm


def period_metrics(row: dict[str, Any], prefix: str = "p_") -> PeriodMetrics | None:
    code = row.get(f"{prefix}code")
    if not code:
        return None
    partial = bool(row.get(f"{prefix}partial"))
    end = row.get(f"{prefix}end_date")
    return PeriodMetrics(
        code=code, title=per.title(code, partial=partial, end=end), start=row.get(f"{prefix}start_date"), end=end,
        from_first_price=bool(row.get(f"{prefix}from_first_price")),
        partial=partial, **{f: row.get(f"{prefix}{f}") for f in PERIOD_FIELDS if f not in ("start_date", "end_date", "partial")},
    )


def _period_join(code: str | None):
    p = fund_periods.alias("p")
    joined = funds.outerjoin(p, and_(p.c.fund_id == funds.c.id, p.c.code == (code or "")))
    cols = [p.c.code.label("p_code"), *[p.c[f].label(f"p_{f}") for f in PERIOD_FIELDS]]
    cols.append(_from_first_price(p).label("p_from_first_price"))
    return p, joined, cols


def _order(p, sort: str, order: str):
    direction = desc if order == "desc" else asc
    col = p.c[sort] if sort in PERIOD_SORTS else FUND_SORTS.get(sort, funds.c.nav_mln)
    return [nulls_last(direction(col)), funds.c.nav_mln.desc().nulls_last(), funds.c.name]


@router.get("/periods", summary="Периоды, за которые есть показатели фондов")
def list_periods(f: FundFilters = Depends(), session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    available = available_periods(session, f.conditions())
    return jsonable_encoder({"items": available, "default": default_period(available)})


@router.get("/funds", response_model=FundPage, summary="Список фондов с фильтрами и показателями за период")
def list_funds(
    f: FundFilters = Depends(),
    period: str | None = Query(None, description="Код периода показателей: 2025, 2026-Q3, 12M …; по умолчанию 12M"),
    sort: str = Query("nav_mln", description="Сортировка: " + ", ".join([*FUND_SORTS, *PERIOD_SORTS])),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    conds = f.conditions()
    code = _check_period(period) or default_period(available_periods(session))
    p, joined, pcols = _period_join(code)
    total = session.scalar(select(func.count()).select_from(funds).where(*conds)) or 0
    rows = session.execute(
        select(*LIST_COLUMNS, document_count_col(), *pcols).select_from(joined).where(*conds)
        .order_by(*_order(p, sort, order)).limit(limit).offset(offset)
    ).mappings()
    items = []
    for r in rows:
        r = dict(r)
        items.append(FundListItem(**{k: r[k] for k in FundListItem.model_fields if k in r and k != "period"},
                                  period=period_metrics(r)))
    comparable = comparable_return(p)
    t = session.execute(
        select(
            func.sum(funds.c.nav_mln), func.sum(p.c.flow_mln), func.sum(p.c.profit_mln), func.sum(p.c.payouts_mln),
            func.avg(funds.c.ter_pct), func.avg(comparable), func.count(comparable),
            func.percentile_cont(0.5).within_group(comparable),
        ).select_from(joined).where(*conds)
    ).one()
    totals = {
        "nav_mln": t[0], "flow_mln": t[1], "profit_mln": t[2], "payouts_mln": t[3],
        "avg_ter_pct": round(t[4], 4) if t[4] is not None else None,
        "avg_return_total_pct": round(t[5], 4) if t[5] is not None else None, "with_return": t[6],
        "median_return_total_pct": round(t[7], 4) if t[7] is not None else None,
    }
    return FundPage(items=items, total=total, period=code, totals=totals)


@router.get("/funds/facets", summary="Значения фильтров с количеством фондов")
def facets(session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    alive = funds.c.deleted_at.is_(None)

    def counts(col):
        rows = session.execute(select(col, func.count()).where(alive, col.is_not(None)).group_by(col).order_by(func.count().desc()))
        return [{"value": v, "count": n} for v, n in rows]

    tags = session.execute(
        select(func.unnest(funds.c.tags).label("tag"), func.count()).where(alive).group_by("tag").order_by("tag")
    ).all()
    rng = session.execute(
        select(func.min(funds.c.nav_mln), func.max(funds.c.nav_mln), func.min(funds.c.ter_pct), func.max(funds.c.ter_pct),
               func.min(funds.c.as_of), func.max(funds.c.as_of)).where(alive)
    ).one()
    available = available_periods(session)
    return jsonable_encoder({
        "management_company": counts(funds.c.management_company),
        "fund_type": counts(funds.c.fund_type),
        "asset_class": counts(funds.c.asset_class),
        "status": counts(funds.c.status),
        "investor_access": counts(funds.c.investor_access),
        "management_style": counts(funds.c.management_style),
        "payout_policy": counts(funds.c.payout_policy),
        "uk_link_status": counts(funds.c.uk_link_status),
        "tag": [{"value": t, "count": n} for t, n in tags],
        "ranges": {"nav": [rng[0], rng[1]], "ter": [rng[2], rng[3]], "as_of": [rng[4], rng[5]]},
        "periods": available,
        "default_period": default_period(available),
    })


@router.get("/funds/export.xlsx", summary="Выгрузка фондов в Excel в формате «Монитор ОПИФ» (те же фильтры, что у списка)")
def export_funds(
    f: FundFilters = Depends(),
    periods: list[str] = Query(default_factory=list, description="Периоды для листа «Монитор». По умолчанию – все, кроме кварталов (они на листе «Кварталы»): только такой файл можно исправить и загрузить обратно без потери данных"),
    sort: str = "nav_mln",
    order: str = Query("desc", pattern="^(asc|desc)$"),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    p, joined, _cols = _period_join(None)
    rows = [
        dict(r) for r in session.execute(
            select(*LIST_COLUMNS, funds.c.data).where(*f.conditions()).order_by(*_order(p, sort if sort in FUND_SORTS else "nav_mln", order)).limit(20000)
        ).mappings()
    ]
    available = available_periods(session, f.conditions())
    chosen = [c for c in (_check_period(x) for x in periods) if c]
    content = funds_workbook(rows, available, chosen or None)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="pif-monitor-{stamp}.xlsx"'},
    )


# ----------------------------------------------------------------- fund card
def _get_fund(session: Session, fund_id: uuid.UUID, *, include_deleted: bool = False) -> dict[str, Any]:
    q = select(funds).where(funds.c.id == fund_id)
    if not include_deleted:
        q = q.where(funds.c.deleted_at.is_(None))
    row = session.execute(q).mappings().first()
    if row is None:
        raise NotFound("Фонд не найден")
    return dict(row)


def _median(xs: list[float | None]) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 4) if xs else None


def peer_stats(rows: list[dict[str, Any]], fund_id: Any, code: str) -> dict[str, Any]:
    """Medians and ranks of one fund among its peers for the period.

    Each metric is ranked only among the peers that have a value for it, so «3 из 43»
    means 43 funds of the class reported the metric for this period; `count` is the
    size of the class as a whole.
    """

    def values(key: str) -> list[float]:
        return [r[key] for r in rows if r[key] is not None]

    def rank(key: str, reverse: bool = True) -> int | None:
        own = next((r[key] for r in rows if r["id"] == fund_id), None)
        if own is None:
            return None
        return 1 + sum(1 for v in values(key) if (v > own if reverse else v < own))

    flows = values("flow_mln")
    return {
        "period": code,
        "count": len(rows),
        "count_return": len(values("return_total_pct")),
        "count_flow": len(flows),
        "count_nav": len(values("nav_mln")),
        "count_ter": len(values("ter_pct")),
        "median_return_total_pct": _median(values("return_total_pct")),
        "median_ter_pct": _median(values("ter_pct")),
        "median_nav_mln": _median(values("nav_mln")),
        "flow_mln": round(sum(flows), 4) if flows else None,
        "rank_return": rank("return_total_pct"),
        "rank_nav": rank("nav_mln"),
        "rank_ter": rank("ter_pct", reverse=False),
        "rank_flow": rank("flow_mln"),
    }


def _peers(session: Session, f: dict[str, Any], code: str) -> dict[str, Any]:
    """Where the fund stands among funds of its asset class: medians and ranks for the period."""
    p = fund_periods.alias("p")
    rows = session.execute(
        select(funds.c.id, funds.c.nav_mln, funds.c.ter_pct, comparable_return(p), p.c.flow_mln)
        .select_from(funds.outerjoin(p, and_(p.c.fund_id == funds.c.id, p.c.code == code)))
        .where(funds.c.deleted_at.is_(None), funds.c.asset_class == f["asset_class"], funds.c.fund_type == f["fund_type"])
    ).mappings().all()
    return peer_stats([dict(r) for r in rows], f["id"], code)


def _similar(session: Session, f: dict[str, Any], code: str, limit: int = 8) -> list[dict[str, Any]]:
    """Comparable funds: same asset class and type, ranked by payouts, management style, size and fees."""
    p, joined, pcols = _period_join(code)
    rows = session.execute(
        select(*LIST_COLUMNS, *pcols).select_from(joined).where(
            funds.c.deleted_at.is_(None), funds.c.id != f["id"], funds.c.asset_class == f["asset_class"],
            funds.c.fund_type == f["fund_type"],
        ).limit(1000)
    ).mappings().all()

    def score(r) -> float:
        s = 1.5 if (r["payout_policy"] == "none") == (f["payout_policy"] == "none") else 0
        s += 1.0 if r["management_style"] and r["management_style"] == f["management_style"] else 0
        s += 0.5 if r["specialization"] and r["specialization"] == f["specialization"] else 0
        if r["nav_mln"] and f["nav_mln"]:
            s -= min(abs(math.log10(r["nav_mln"] / f["nav_mln"])), 2) / 2
        if r["ter_pct"] is not None and f["ter_pct"] is not None:
            s -= min(abs(r["ter_pct"] - f["ter_pct"]), 2) / 2
        return s

    ranked = sorted(rows, key=score, reverse=True)[:limit]
    out = []
    for r in ranked:
        r = dict(r)
        out.append({**{k: r[k] for k in r if not k.startswith("p_")}, "period": period_metrics(r)})
    return out


def card_periods(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for code, values in (data.get("periods") or {}).items():
        parsed = per.parse(code)
        if parsed is None:
            continue
        end = values.get("end")
        out.append({
            "code": code, "kind": parsed.kind, "year": parsed.year, "quarter": parsed.quarter, "months": parsed.months,
            "title": per.title(code, partial=bool(values.get("partial")), end=date.fromisoformat(end) if end else None),
            **values,
        })
    out.sort(key=lambda x: per.sort_key(x["code"]))
    return out


@router.get("/funds/{fund_id}", summary="Карточка фонда")
def get_fund(
    fund_id: uuid.UUID,
    period: str | None = Query(None, description="Период для сравнения с фондами того же класса (по умолчанию 12M)"),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    f = _get_fund(session, fund_id, include_deleted=True)
    code = _check_period(period) or default_period(available_periods(session)) or "12M"
    docs = session.execute(
        select(documents).where(documents.c.fund_id == fund_id).order_by(documents.c.kind, documents.c.title)
    ).mappings().all()
    revisions = session.scalar(select(func.count()).select_from(fund_revisions).where(fund_revisions.c.fund_id == fund_id))
    last_import = None
    if f["last_import_id"]:
        last_import = session.execute(
            select(imports.c.id, imports.c.created_at, imports.c.created_by, imports.c.source, imports.c.filename)
            .where(imports.c.id == f["last_import_id"])
        ).mappings().first()
    f.pop("search_text", None)
    f.pop("name_key", None)
    return jsonable_encoder({
        **f,
        "periods": card_periods(f["data"]),
        "documents": [dict(d) for d in docs],
        "revision_count": revisions,
        "last_import": dict(last_import) if last_import else None,
        "peers": _peers(session, f, code),
        "similar": _similar(session, f, code),
    })


@router.get("/funds/{fund_id}/revisions", summary="История изменений карточки")
def list_revisions(fund_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    rows = session.execute(
        select(
            fund_revisions.c.version, fund_revisions.c.action, fund_revisions.c.changes, fund_revisions.c.import_id,
            fund_revisions.c.changed_by, fund_revisions.c.changed_at,
        ).where(fund_revisions.c.fund_id == fund_id).order_by(fund_revisions.c.version.desc())
    ).mappings().all()
    return jsonable_encoder([dict(r) for r in rows])


@router.get("/funds/{fund_id}/revisions/{version}", summary="Карточка в указанной версии")
def get_revision(fund_id: uuid.UUID, version: int, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    row = session.execute(
        select(fund_revisions).where(fund_revisions.c.fund_id == fund_id, fund_revisions.c.version == version)
    ).mappings().first()
    if row is None:
        raise NotFound("Версия не найдена")
    return jsonable_encoder(dict(row))


class AnalystEdit(BaseModel):
    score: str | None = Field(None, max_length=100)
    comment: str | None = Field(None, max_length=4000)
    tags: list[str] | None = Field(None, max_length=30)


def _save_edit(session: Session, f: dict[str, Any], data: dict[str, Any], action: str, user: Principal, summary: str):
    card = FundIn.model_validate(data)
    new_data = card_json(card)
    changes = card_diff(f["data"], new_data)
    if not changes:
        return False
    version = f["version"] + 1
    session.execute(
        update(funds).where(funds.c.id == f["id"]).values(
            **columns(card), data=new_data, version=version, updated_at=datetime.now(timezone.utc), updated_by=user.username,
        )
    )
    replace_periods(session, f["id"], card)
    session.execute(
        insert(fund_revisions).values(
            fund_id=f["id"], version=version, action=action, data=new_data, changes=changes, changed_by=user.username,
        )
    )
    audit.record(session, actor=user, entity_type="fund", entity_id=str(f["id"]), action=f"fund_{action}",
                 summary=summary, changes=changes)
    return True


@router.patch("/funds/{fund_id}/analyst", summary="Оценка и комментарий аналитика, метки")
def edit_analyst(fund_id: uuid.UUID, body: AnalystEdit, session: Session = Depends(get_session),
                 user: Principal = Depends(require_operator)):
    f = _get_fund(session, fund_id)
    data = dict(f["data"])
    analyst = dict(data.get("analyst") or {})
    fields = body.model_fields_set
    if "score" in fields:
        analyst["score"] = body.score
    if "comment" in fields:
        analyst["comment"] = body.comment
    data["analyst"] = analyst
    if "tags" in fields:
        data["tags"] = [t.strip() for t in body.tags or [] if t.strip()]
    if _save_edit(session, f, data, "edit", user, f"Изменены заметки аналитика: «{f['name']}» ({f['management_company']})"):
        session.commit()
    return get_fund(fund_id, None, session, user)


@router.delete("/funds/{fund_id}", summary="Удалить фонд (в архив; можно восстановить)")
def delete_fund(fund_id: uuid.UUID, session: Session = Depends(get_session), user: Principal = Depends(require_operator)):
    f = _get_fund(session, fund_id)
    version = f["version"] + 1
    session.execute(
        update(funds).where(funds.c.id == fund_id).values(
            deleted_at=func.now(), deleted_by=user.username, version=version, updated_at=func.now(), updated_by=user.username,
        )
    )
    session.execute(
        insert(fund_revisions).values(fund_id=fund_id, version=version, action="delete", data=f["data"], changed_by=user.username)
    )
    audit.record(session, actor=user, entity_type="fund", entity_id=str(fund_id), action="fund_delete",
                 summary=f"Удалён фонд «{f['name']}» ({f['management_company']})")
    session.commit()
    return {"status": "deleted"}


@router.post("/funds/{fund_id}/restore", summary="Восстановить удалённый фонд")
def restore_fund(fund_id: uuid.UUID, session: Session = Depends(get_session), user: Principal = Depends(require_operator)):
    f = _get_fund(session, fund_id, include_deleted=True)
    if f["deleted_at"] is not None:
        version = f["version"] + 1
        session.execute(
            update(funds).where(funds.c.id == fund_id).values(
                deleted_at=None, deleted_by=None, version=version, updated_at=func.now(), updated_by=user.username,
            )
        )
        session.execute(
            insert(fund_revisions).values(fund_id=fund_id, version=version, action="restore", data=f["data"],
                                          changed_by=user.username)
        )
        audit.record(session, actor=user, entity_type="fund", entity_id=str(fund_id), action="fund_restore",
                     summary=f"Восстановлен фонд «{f['name']}» ({f['management_company']})")
        session.commit()
    return get_fund(fund_id, None, session, user)


@router.get("/deleted-funds", summary="Удалённые фонды")
def deleted_funds(session: Session = Depends(get_session), _: Principal = Depends(require_operator)):
    rows = session.execute(
        select(funds.c.id, funds.c.name, funds.c.management_company, funds.c.key, funds.c.deleted_at, funds.c.deleted_by)
        .where(funds.c.deleted_at.is_not(None)).order_by(funds.c.deleted_at.desc())
    ).mappings().all()
    return jsonable_encoder([dict(r) for r in rows])
