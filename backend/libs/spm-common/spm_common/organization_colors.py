"""Shared palette API. Each catalog owns its data, permissions and transaction."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, MetaData, Table, Text, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .audit import AuditLog
from .auth import Principal, require_operator, require_viewer
from .db import get_session
from .errors import AppError

Name = Annotated[str, Field(min_length=1, max_length=200)]
HexColor = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class PalettePatch(BaseModel):
    changes: dict[Name, HexColor | None] = Field(min_length=1, description="Название → #RRGGBB или null для автоцвета")


def color_table(metadata: MetaData) -> Table:
    return Table(
        "organization_colors", metadata,
        Column("name", Text, primary_key=True),
        Column("color", Text),  # null restores the stable automatic color
        Column("updated_by", Text, nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    )


def color_router(organization: Column, colors: Table) -> APIRouter:
    router = APIRouter(prefix="/organization-colors", tags=["organization-colors"])
    service = colors.schema
    audit = AuditLog(service)
    label = "Эмитент" if service == "catalog" else "УК"
    # Use exactly the same grouping as the dashboards, independent of the current filters.
    groups = (
        select(organization.label("name"), func.count().label("count"))
        .where(organization.table.c.deleted_at.is_(None))
        .group_by(organization)
        .subquery()
    )
    palette = (
        select(groups.c.name, groups.c.count, colors.c.color)
        .select_from(groups.outerjoin(colors, groups.c.name == colors.c.name))
        .order_by(groups.c.name)
    )

    @router.get("", summary="Цвета организаций и количество выпусков или фондов")
    def read_colors(session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
        return session.execute(palette).mappings().all()

    @router.patch("", summary="Изменить цвета организаций для всех пользователей")
    def save_colors(body: PalettePatch, session: Session = Depends(get_session), actor: Principal = Depends(require_operator)):
        names = sorted(body.changes)
        known = set(session.scalars(select(groups.c.name).where(groups.c.name.in_(names))))
        if missing := set(names) - known:
            raise AppError(f"Организация «{min(missing)}» отсутствует в каталоге. Обновите список.")

        # Lock in a consistent order, including when two operators edit a new group.
        session.execute(
            insert(colors).values([{"name": name, "updated_by": actor.sub} for name in names])
            .on_conflict_do_nothing(index_elements=[colors.c.name])
        )
        current = session.execute(
            select(colors.c.name, colors.c.color).where(colors.c.name.in_(names))
            .order_by(colors.c.name).with_for_update()
        ).all()
        for name, old in current:
            value = body.changes[name]
            color = value.upper() if value else None
            if color == old:
                continue
            session.execute(
                update(colors).where(colors.c.name == name)
                .values(color=color, updated_by=actor.sub, updated_at=func.now())
            )
            audit.record(
                session, actor=actor, entity_type="organization_color", entity_id=name, action="update",
                summary=f"{label} «{name}», цвет: {old or 'авто'} → {color or 'авто'}",
                changes={"color": {"old": old, "new": color}},
            )
        result = session.execute(palette).mappings().all()
        session.commit()
        return result

    return router
