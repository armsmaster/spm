"""Product filters shared by the catalog list, export, facets and the dashboard (same query parameters)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from fastapi import Query
from sqlalchemy import and_, exists, func, or_, select

from .models import documents, products, valuations

ACTIVE_STATUSES = ("planned", "placing", "outstanding", "otc_active")


def _multi(description: str):
    return Query(default_factory=list, description=description)


@dataclass
class ProductFilters:
    q: str | None = Query(None, description="Поиск по названию, серии, ISIN, базовому активу, описанию")
    issuer_group: list[str] = _multi("Группа эмитента (можно несколько)")
    product_type: list[str] = _multi("Вид продукта (код)")
    asset_class: list[str] = _multi("Класс базового актива (код)")
    status: list[str] = _multi("Статус (код)")
    active: bool | None = Query(None, description="true — только действующие (не погашенные) предложения")
    protection_type: list[str] = _multi("Защита капитала (код)")
    investor_access: list[str] = _multi("Доступность: qualified | retail | undisclosed")
    currency: list[str] = _multi("Валюта")
    legal_form: list[str] = _multi("Юридическая форма (код)")
    underlying: list[str] = _multi("Код базового актива (SBER, IMOEX …): продукты, где он встречается")
    tag: list[str] = _multi("Метка")
    isin: str | None = None
    key: str | None = None
    yield_min: float | None = Query(None, description="Ориентир дохода от, % годовых")
    yield_max: float | None = None
    tenor_min: float | None = Query(None, description="Срок от, лет")
    tenor_max: float | None = None
    risk_min: int | None = None
    risk_max: int | None = None
    placed_from: date | None = Query(None, description="Начало размещения с")
    placed_to: date | None = None
    autocall: bool | None = None
    has_documents: bool | None = None
    has_valuation: bool | None = None

    def conditions(self, today: date | None = None) -> list:
        c = products.c
        conds = [c.deleted_at.is_(None)]
        if self.q:
            for word in self.q.lower().split():
                conds.append(c.search_text.contains(word, autoescape=True))
        for col, values in (
            (c.issuer_group, self.issuer_group), (c.product_type, self.product_type), (c.asset_class, self.asset_class),
            (c.status, self.status), (c.protection_type, self.protection_type),
            (c.investor_access, self.investor_access), (c.currency, self.currency), (c.legal_form, self.legal_form),
        ):
            values = [v for v in values if v]
            if values:
                conds.append(col.in_(values))
        if self.active is not None:
            today = today or date.today()
            act = and_(c.status.in_(ACTIVE_STATUSES), or_(c.maturity_date.is_(None), c.maturity_date >= today))
            conds.append(act if self.active else ~act)
        if self.underlying:
            conds.append(c.underlying_codes.overlap([u.upper() for u in self.underlying]))
        if self.tag:
            conds.append(c.tags.overlap(self.tag))
        if self.isin:
            conds.append(c.isin == self.isin.strip().upper())
        if self.key:
            conds.append(c.key == self.key)
        for col, lo, hi in (
            (c.target_yield_pa, self.yield_min, self.yield_max),
            (c.tenor_years, self.tenor_min, self.tenor_max),
            (c.risk_rating, self.risk_min, self.risk_max),
            (c.placement_date, self.placed_from, self.placed_to),
        ):
            if lo is not None:
                conds.append(col >= lo)
            if hi is not None:
                conds.append(col <= hi)
        if self.autocall is not None:
            conds.append(c.autocall.is_(self.autocall))
        if self.has_documents is not None:
            e = exists(select(documents.c.id).where(documents.c.product_id == c.id))
            conds.append(e if self.has_documents else ~e)
        if self.has_valuation is not None:
            e = exists(select(valuations.c.id).where(valuations.c.product_id == c.id))
            conds.append(e if self.has_valuation else ~e)
        return conds


def document_count_col():
    return (
        select(func.count()).select_from(documents).where(documents.c.product_id == products.c.id)
        .correlate(products).scalar_subquery().label("document_count")
    )


def latest_valuation_cols():
    """Margin of the latest valuation of each product (correlated subqueries)."""

    def latest(col, label):
        return (
            select(col).where(valuations.c.product_id == products.c.id)
            .order_by(valuations.c.valued_at.desc(), valuations.c.created_at.desc()).limit(1)
            .correlate(products).scalar_subquery().label(label)
        )

    return latest(valuations.c.margin_pct, "last_margin_pct"), latest(valuations.c.margin_pa, "last_margin_pa")
