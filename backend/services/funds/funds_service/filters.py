"""Fund filters shared by the catalog list, export, facets and the dashboard (same query parameters)."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Query
from sqlalchemy import exists, func, select

from .models import documents, funds

NO_PAYOUTS = ("none", "undisclosed")


def _multi(description: str):
    return Query(default_factory=list, description=description)


@dataclass
class FundFilters:
    q: str | None = Query(None, description="Поиск по названию, УК, стратегии, ISIN, номеру правил")
    management_company: list[str] = _multi("Управляющая компания (можно несколько)")
    fund_type: list[str] = _multi("Тип фонда: open, exchange, interval, closed")
    asset_class: list[str] = _multi("Класс активов (код)")
    status: list[str] = _multi("Статус фонда (код)")
    investor_access: list[str] = _multi("Доступность: retail | qualified | undisclosed")
    management_style: list[str] = _multi("Стиль управления: active | passive")
    payout_policy: list[str] = _multi("Выплаты дохода: none, monthly, quarterly …")
    has_payouts: bool | None = Query(None, description="true – только фонды с выплатой дохода")
    uk_link_status: list[str] = _multi("Ссылка на сайт УК: confirmed | unconfirmed")
    tag: list[str] = _multi("Метка")
    key: str | None = None
    isin: str | None = None
    nav_min: float | None = Query(None, description="СЧА от, млн руб.")
    nav_max: float | None = None
    ter_min: float | None = Query(None, description="TER от, % в год")
    ter_max: float | None = None
    fee_min: float | None = Query(None, description="Вознаграждение УК от, % в год")
    fee_max: float | None = None
    has_documents: bool | None = None

    def conditions(self) -> list:
        c = funds.c
        conds = [c.deleted_at.is_(None)]
        if self.q:
            for word in self.q.lower().replace("ё", "е").split():
                conds.append(c.search_text.contains(word, autoescape=True))
        for col, values in (
            (c.management_company, self.management_company), (c.fund_type, self.fund_type),
            (c.asset_class, self.asset_class), (c.status, self.status), (c.investor_access, self.investor_access),
            (c.management_style, self.management_style), (c.payout_policy, self.payout_policy),
            (c.uk_link_status, self.uk_link_status),
        ):
            values = [v for v in values if v]
            if values:
                conds.append(col.in_(values))
        if self.has_payouts is not None:
            conds.append(c.payout_policy.not_in(NO_PAYOUTS) if self.has_payouts else c.payout_policy.in_(NO_PAYOUTS))
        if self.tag:
            conds.append(c.tags.overlap(self.tag))
        if self.key:
            conds.append(c.key == self.key)
        if self.isin:
            conds.append(c.isin == self.isin.strip().upper())
        for col, lo, hi in (
            (c.nav_mln, self.nav_min, self.nav_max),
            (c.ter_pct, self.ter_min, self.ter_max),
            (c.management_fee_pct, self.fee_min, self.fee_max),
        ):
            if lo is not None:
                conds.append(col >= lo)
            if hi is not None:
                conds.append(col <= hi)
        if self.has_documents is not None:
            e = exists(select(documents.c.id).where(documents.c.fund_id == c.id))
            conds.append(e if self.has_documents else ~e)
        return conds


def document_count_col():
    return (
        select(func.count()).select_from(documents).where(documents.c.fund_id == funds.c.id)
        .correlate(funds).scalar_subquery().label("document_count")
    )
