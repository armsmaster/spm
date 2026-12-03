"""Catalog of issues: list with filters, product card, history, analyst notes, Excel export."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import asc, desc, func, insert, nulls_last, select, update
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal, require_operator, require_viewer
from spm_common.db import get_session
from spm_common.errors import NotFound

from . import reference as ref
from .export_xlsx import products_workbook
from .filters import ACTIVE_STATUSES, ProductFilters, document_count_col, latest_valuation_cols
from .models import documents, imports, product_revisions, products, valuations
from .normalize import card_diff, columns
from .schemas import ProductIn, ProductListItem, ProductPage

router = APIRouter(tags=["products"])
audit = AuditLog("catalog")

LIST_COLUMNS = [
    products.c.id, products.c.key, products.c.isin, products.c.issuer_group, products.c.issuer, products.c.series,
    products.c.name, products.c.status, products.c.placement_date, products.c.maturity_date, products.c.tenor_years,
    products.c.product_type, products.c.subtype, products.c.asset_class, products.c.underlying_codes,
    products.c.protection_type, products.c.protection_level, products.c.investor_access, products.c.currency,
    products.c.legal_form, products.c.risk_rating, products.c.target_yield_pa, products.c.moderate_pa,
    products.c.moderate_compound_pa, products.c.coupon_pa, products.c.issue_price_pct, products.c.autocall,
    products.c.issue_amount, products.c.placed_amount, products.c.tags, products.c.created_at, products.c.updated_at,
]

SORTS = {
    "placement_date": products.c.placement_date,
    "maturity_date": products.c.maturity_date,
    "updated_at": products.c.updated_at,
    "created_at": products.c.created_at,
    "target_yield_pa": products.c.target_yield_pa,
    "moderate_pa": products.c.moderate_pa,
    "moderate_compound_pa": products.c.moderate_compound_pa,
    "tenor_years": products.c.tenor_years,
    "risk_rating": products.c.risk_rating,
    "issuer_group": products.c.issuer_group,
    "series": products.c.series,
    "product_type": products.c.product_type,
    "protection_level": products.c.protection_level,
    "issue_price_pct": products.c.issue_price_pct,
    "placed_amount": products.c.placed_amount,
}


def list_query(f: ProductFilters, sort: str = "placement_date", order: str = "desc"):
    col = SORTS.get(sort, products.c.placement_date)
    direction = desc if order == "desc" else asc
    return (
        select(*LIST_COLUMNS, document_count_col(), *latest_valuation_cols())
        .where(*f.conditions())
        .order_by(nulls_last(direction(col)), products.c.issuer_group, products.c.series)
    )


@router.get("/products", response_model=ProductPage, summary="Список выпусков с фильтрами")
def list_products(
    f: ProductFilters = Depends(),
    sort: str = Query("placement_date", description="Поле сортировки: " + ", ".join(SORTS)),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    total = session.scalar(select(func.count()).select_from(products).where(*f.conditions())) or 0
    rows = session.execute(list_query(f, sort, order).limit(limit).offset(offset)).mappings()
    return ProductPage(items=[ProductListItem(**r) for r in rows], total=total)


@router.get("/products/facets", summary="Значения фильтров с количеством выпусков")
def facets(session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    alive = products.c.deleted_at.is_(None)

    def counts(col):
        rows = session.execute(select(col, func.count()).where(alive, col.is_not(None)).group_by(col).order_by(func.count().desc()))
        return [{"value": v, "count": n} for v, n in rows]

    und = session.execute(
        select(func.unnest(products.c.underlying_codes).label("code"), func.count())
        .where(alive).group_by("code").order_by(func.count().desc()).limit(300)
    ).all()
    tags = session.execute(
        select(func.unnest(products.c.tags).label("tag"), func.count()).where(alive).group_by("tag").order_by("tag")
    ).all()
    rng = session.execute(
        select(
            func.min(products.c.target_yield_pa), func.max(products.c.target_yield_pa),
            func.min(products.c.tenor_years), func.max(products.c.tenor_years),
            func.min(products.c.placement_date), func.max(products.c.placement_date),
        ).where(alive)
    ).one()
    return {
        "issuer_group": counts(products.c.issuer_group),
        "product_type": counts(products.c.product_type),
        "asset_class": counts(products.c.asset_class),
        "status": counts(products.c.status),
        "protection_type": counts(products.c.protection_type),
        "investor_access": counts(products.c.investor_access),
        "currency": counts(products.c.currency),
        "legal_form": counts(products.c.legal_form),
        "risk_rating": counts(products.c.risk_rating),
        "underlying": [
            {"value": c, "count": n, "name": ref.KNOWN_BY_CODE[c].name if c in ref.KNOWN_BY_CODE else c} for c, n in und
        ],
        "tag": [{"value": t, "count": n} for t, n in tags],
        "ranges": {
            "yield": [rng[0], rng[1]], "tenor": [rng[2], rng[3]],
            "placement": [rng[4].isoformat() if rng[4] else None, rng[5].isoformat() if rng[5] else None],
        },
    }


@router.get("/products/export.xlsx", summary="Выгрузка выпусков в Excel (те же фильтры, что у списка)")
def export_products(
    f: ProductFilters = Depends(),
    sort: str = "placement_date",
    order: str = Query("desc", pattern="^(asc|desc)$"),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    q = select(*LIST_COLUMNS, products.c.data, *latest_valuation_cols()).where(*f.conditions())
    col = SORTS.get(sort, products.c.placement_date)
    q = q.order_by(nulls_last((desc if order == "desc" else asc)(col)), products.c.issuer_group, products.c.series)
    rows = [dict(r) for r in session.execute(q.limit(20000)).mappings()]
    content = products_workbook(rows)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="spm-products-{stamp}.xlsx"'},
    )


def _get_product(session: Session, product_id: uuid.UUID, *, include_deleted: bool = False) -> dict[str, Any]:
    q = select(products).where(products.c.id == product_id)
    if not include_deleted:
        q = q.where(products.c.deleted_at.is_(None))
    row = session.execute(q).mappings().first()
    if row is None:
        raise NotFound("Продукт не найден")
    return dict(row)


def _similar(session: Session, p: dict[str, Any], limit: int = 8) -> list[dict[str, Any]]:
    """Comparable issues: same product type, ranked by shared underlyings, asset class and tenor."""
    rows = session.execute(
        select(*LIST_COLUMNS).where(
            products.c.deleted_at.is_(None), products.c.id != p["id"], products.c.product_type == p["product_type"],
        ).limit(500)
    ).mappings()
    own = set(p["underlying_codes"] or [])
    today = date.today()

    def score(r) -> float:
        s = 3.0 * len(own & set(r["underlying_codes"] or []))
        s += 1.5 if r["asset_class"] == p["asset_class"] else 0
        s += 1.0 if r["protection_type"] == p["protection_type"] else 0
        s += 0.5 if r["status"] in ACTIVE_STATUSES and (r["maturity_date"] is None or r["maturity_date"] >= today) else 0
        if r["tenor_years"] is not None and p["tenor_years"] is not None:
            s -= min(abs(r["tenor_years"] - p["tenor_years"]), 3) / 2
        return s

    ranked = sorted(rows, key=score, reverse=True)[:limit]
    return [dict(r) for r in ranked]


@router.get("/products/{product_id}", summary="Карточка выпуска")
def get_product(product_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    p = _get_product(session, product_id, include_deleted=True)
    docs = session.execute(
        select(documents).where(documents.c.product_id == product_id).order_by(documents.c.kind, documents.c.title)
    ).mappings().all()
    vals = session.execute(
        select(valuations).where(valuations.c.product_id == product_id)
        .order_by(valuations.c.valued_at.desc(), valuations.c.created_at.desc())
    ).mappings().all()
    revisions = session.scalar(
        select(func.count()).select_from(product_revisions).where(product_revisions.c.product_id == product_id)
    )
    last_import = None
    if p["last_import_id"]:
        last_import = session.execute(
            select(imports.c.id, imports.c.created_at, imports.c.created_by, imports.c.source, imports.c.filename)
            .where(imports.c.id == p["last_import_id"])
        ).mappings().first()
    p.pop("search_text", None)
    return jsonable_encoder({
        **p,
        "documents": [dict(d) for d in docs],
        "valuations": [dict(v) for v in vals],
        "revision_count": revisions,
        "last_import": dict(last_import) if last_import else None,
        "similar": _similar(session, p),
    })


@router.get("/products/{product_id}/revisions", summary="История изменений карточки")
def list_revisions(product_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    rows = session.execute(
        select(
            product_revisions.c.version, product_revisions.c.action, product_revisions.c.changes,
            product_revisions.c.import_id, product_revisions.c.changed_by, product_revisions.c.changed_at,
        ).where(product_revisions.c.product_id == product_id).order_by(product_revisions.c.version.desc())
    ).mappings().all()
    return jsonable_encoder([dict(r) for r in rows])


@router.get("/products/{product_id}/revisions/{version}", summary="Карточка в указанной версии")
def get_revision(
    product_id: uuid.UUID, version: int, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)
):
    row = session.execute(
        select(product_revisions).where(product_revisions.c.product_id == product_id, product_revisions.c.version == version)
    ).mappings().first()
    if row is None:
        raise NotFound("Версия не найдена")
    return jsonable_encoder(dict(row))


class AnalystEdit(BaseModel):
    score: str | None = Field(None, max_length=100)
    comment: str | None = Field(None, max_length=4000)
    tags: list[str] | None = Field(None, max_length=30)


def _save_edit(session: Session, p: dict[str, Any], data: dict[str, Any], action: str, user: Principal, summary: str):
    card = ProductIn.model_validate(data)
    from .normalize import card_json

    new_data = card_json(card)
    changes = card_diff(p["data"], new_data)
    if not changes:
        return False
    version = p["version"] + 1
    session.execute(
        update(products).where(products.c.id == p["id"]).values(
            **columns(card), data=new_data, version=version, updated_at=datetime.now(timezone.utc), updated_by=user.username,
        )
    )
    session.execute(
        insert(product_revisions).values(
            product_id=p["id"], version=version, action=action, data=new_data, changes=changes, changed_by=user.username,
        )
    )
    audit.record(session, actor=user, entity_type="product", entity_id=str(p["id"]), action=f"product_{action}",
                 summary=summary, changes=changes)
    return True


@router.patch("/products/{product_id}/analyst", summary="Оценка и комментарий аналитика, метки")
def edit_analyst(
    product_id: uuid.UUID, body: AnalystEdit, session: Session = Depends(get_session), user: Principal = Depends(require_operator)
):
    p = _get_product(session, product_id)
    data = dict(p["data"])
    analyst = dict(data.get("analyst") or {})
    fields = body.model_fields_set
    if "score" in fields:
        analyst["score"] = body.score
    if "comment" in fields:
        analyst["comment"] = body.comment
    data["analyst"] = analyst
    if "tags" in fields:
        data["tags"] = [t.strip() for t in body.tags or [] if t.strip()]
    title = f"{p['issuer_group']} {p['series']}"
    if _save_edit(session, p, data, "edit", user, f"Изменены заметки аналитика: {title}"):
        session.commit()
    return get_product(product_id, session, user)


@router.delete("/products/{product_id}", summary="Удалить выпуск (в архив; можно восстановить)")
def delete_product(product_id: uuid.UUID, session: Session = Depends(get_session), user: Principal = Depends(require_operator)):
    p = _get_product(session, product_id)
    version = p["version"] + 1
    session.execute(
        update(products).where(products.c.id == product_id).values(
            deleted_at=func.now(), deleted_by=user.username, version=version, updated_at=func.now(), updated_by=user.username,
        )
    )
    session.execute(
        insert(product_revisions).values(product_id=product_id, version=version, action="delete", data=p["data"],
                                         changed_by=user.username)
    )
    audit.record(session, actor=user, entity_type="product", entity_id=str(product_id), action="product_delete",
                 summary=f"Удалён продукт {p['issuer_group']} {p['series']}")
    session.commit()
    return {"status": "deleted"}


@router.post("/products/{product_id}/restore", summary="Восстановить удалённый выпуск")
def restore_product(product_id: uuid.UUID, session: Session = Depends(get_session), user: Principal = Depends(require_operator)):
    p = _get_product(session, product_id, include_deleted=True)
    if p["deleted_at"] is not None:
        version = p["version"] + 1
        session.execute(
            update(products).where(products.c.id == product_id).values(
                deleted_at=None, deleted_by=None, version=version, updated_at=func.now(), updated_by=user.username,
            )
        )
        session.execute(
            insert(product_revisions).values(product_id=product_id, version=version, action="restore", data=p["data"],
                                             changed_by=user.username)
        )
        audit.record(session, actor=user, entity_type="product", entity_id=str(product_id), action="product_restore",
                     summary=f"Восстановлен продукт {p['issuer_group']} {p['series']}")
        session.commit()
    return get_product(product_id, session, user)


@router.get("/deleted-products", summary="Удалённые выпуски")
def deleted_products(session: Session = Depends(get_session), _: Principal = Depends(require_operator)):
    rows = session.execute(
        select(products.c.id, products.c.issuer_group, products.c.series, products.c.name, products.c.isin,
               products.c.deleted_at, products.c.deleted_by)
        .where(products.c.deleted_at.is_not(None)).order_by(products.c.deleted_at.desc())
    ).mappings().all()
    return jsonable_encoder([dict(r) for r in rows])
