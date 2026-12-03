"""Our valuations of competitors' products: theoretical value vs. issue price → the issuer's margin.

margin_pct = issue_price_pct − fair_value_pct (percent of nominal); margin_pa = margin_pct / tenor (years).
"""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal, Role, require_operator, require_viewer
from spm_common.db import get_session
from spm_common.errors import AppError, Forbidden, NotFound

from .models import products, valuations

router = APIRouter(tags=["valuations"])
audit = AuditLog("catalog")


class ValuationIn(BaseModel):
    valued_at: date = Field(default_factory=date.today, description="Дата оценки")
    fair_value_pct: float = Field(ge=0, le=1000, description="Теоретическая стоимость, % номинала")
    issue_price_pct: float | None = Field(None, ge=0, le=1000, description="Цена для клиента, % номинала; по умолчанию — из карточки")
    tenor_years: float | None = Field(None, gt=0, le=50, description="Срок для годовой маржи; по умолчанию — из карточки")
    model: str | None = Field(None, max_length=300, description="Модель / метод: Монте-Карло, Блэк-Шоулз, …")
    inputs: dict[str, Any] = Field(default_factory=dict, description="Входные параметры: волатильность, ставки, корреляции …")
    comment: str | None = Field(None, max_length=4000)


@router.get("/products/{product_id}/valuations", summary="Оценки выпуска")
def list_valuations(product_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    rows = session.execute(
        select(valuations).where(valuations.c.product_id == product_id)
        .order_by(valuations.c.valued_at.desc(), valuations.c.created_at.desc())
    ).mappings().all()
    return jsonable_encoder([dict(r) for r in rows])


@router.post("/products/{product_id}/valuations", status_code=201, summary="Добавить оценку (маржа эмитента)")
def add_valuation(
    product_id: uuid.UUID, body: ValuationIn, session: Session = Depends(get_session), user: Principal = Depends(require_operator)
):
    p = session.execute(
        select(products.c.issuer_group, products.c.series, products.c.issue_price_pct, products.c.tenor_years)
        .where(products.c.id == product_id, products.c.deleted_at.is_(None))
    ).mappings().first()
    if p is None:
        raise NotFound("Продукт не найден")
    price = body.issue_price_pct if body.issue_price_pct is not None else p["issue_price_pct"]
    if price is None:
        raise AppError("В карточке нет цены размещения — укажите issue_price_pct")
    tenor = body.tenor_years or p["tenor_years"]
    margin = round(price - body.fair_value_pct, 4)
    margin_pa = round(margin / tenor, 4) if tenor else None
    vid = uuid.uuid4()
    session.execute(
        insert(valuations).values(
            id=vid, product_id=product_id, valued_at=body.valued_at, fair_value_pct=body.fair_value_pct,
            issue_price_pct=price, margin_pct=margin, margin_pa=margin_pa, model=body.model,
            inputs={**body.inputs, **({"tenor_years": tenor} if tenor else {})}, comment=body.comment,
            created_by=user.username,
        )
    )
    audit.record(
        session, actor=user, entity_type="product", entity_id=str(product_id), action="valuation_add",
        summary=f"Оценка {p['issuer_group']} {p['series']}: стоимость {body.fair_value_pct:.2f}% при цене {price:.2f}% "
                f"→ маржа {margin:.2f}%" + (f" ({margin_pa:.2f}% годовых)" if margin_pa is not None else ""),
    )
    session.commit()
    return jsonable_encoder(dict(session.execute(select(valuations).where(valuations.c.id == vid)).mappings().one()))


@router.delete("/valuations/{valuation_id}", summary="Удалить оценку (автор или администратор)")
def delete_valuation(valuation_id: uuid.UUID, session: Session = Depends(get_session), user: Principal = Depends(require_operator)):
    row = session.execute(select(valuations).where(valuations.c.id == valuation_id)).mappings().first()
    if row is None:
        raise NotFound("Оценка не найдена")
    if row["created_by"] != user.username and not user.has(Role.ADMIN):
        raise Forbidden("Удалить оценку может её автор или администратор")
    session.execute(delete(valuations).where(valuations.c.id == valuation_id))
    audit.record(
        session, actor=user, entity_type="product", entity_id=str(row["product_id"]), action="valuation_delete",
        summary=f"Удалена оценка от {row['valued_at']:%d.%m.%Y} (маржа {row['margin_pct']:.2f}%)",
    )
    session.commit()
    return {"status": "deleted"}


@router.get("/valuations", summary="Последние оценки по всем выпускам")
def recent_valuations(
    limit: int = Query(100, ge=1, le=1000), session: Session = Depends(get_session), _: Principal = Depends(require_viewer)
):
    rows = session.execute(
        select(valuations, products.c.issuer_group, products.c.series, products.c.name, products.c.product_type)
        .join(products, products.c.id == valuations.c.product_id)
        .where(products.c.deleted_at.is_(None))
        .order_by(valuations.c.created_at.desc()).limit(limit)
    ).mappings().all()
    return jsonable_encoder([dict(r) for r in rows])
