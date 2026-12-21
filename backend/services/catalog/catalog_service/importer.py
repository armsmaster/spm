"""Uploads of ``spm.products.v1``: evaluation (preview / dry run) and application (background task).

Every item is validated on its own: one bad card does not reject the others. An application runs in
one transaction (each card in its own savepoint), writes a revision per changed card and an audit record.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, insert, or_, select, update
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal
from spm_common import imports as batches
from spm_common.imports import MAX_AUDIT_FIELDS, humanize_errors, summarize

from .models import imports, product_revisions, products
from .normalize import UI_OWNED_FIELDS, card_diff, card_json, columns, deep_merge, enrich_underlyings, locate_key
from .schemas import ImportIn, ProductIn

audit = AuditLog("catalog")

@dataclass
class Outcome:
    index: int
    action: str  # create | update | unchanged | error
    key: str | None = None
    series: str | None = None
    product_id: uuid.UUID | None = None
    errors: list[dict[str, Any]] = field(default_factory=list)
    changes: dict[str, Any] | None = None
    card: ProductIn | None = None
    data: dict[str, Any] | None = None
    existing: dict[str, Any] | None = None

    def public(self) -> dict[str, Any]:
        return {
            "index": self.index, "key": self.key, "series": self.series, "action": self.action,
            "product_id": str(self.product_id) if self.product_id else None,
            "errors": self.errors, "changes": self.changes,
        }


def _prefetch(session: Session, items: list[Any], *, lock: bool) -> list[dict[str, Any]]:
    keys, isins, group_series = set(), set(), set()
    for raw in items:
        if not isinstance(raw, dict):
            continue
        if k := locate_key(raw):
            keys.add(k)
        if raw.get("isin"):
            isins.add(str(raw["isin"]).strip().upper())
        if raw.get("issuer_group") and raw.get("series"):
            group_series.add(f"{str(raw['issuer_group']).strip()}|{str(raw['series']).strip()}".lower())
    if not (keys or isins or group_series):
        return []
    q = select(
        products.c.id, products.c.key, products.c.isin, products.c.issuer_group, products.c.series,
        products.c.data, products.c.version, products.c.deleted_at,
    ).where(
        or_(
            products.c.key.in_(keys),
            products.c.isin.in_(isins),
            func.lower(products.c.issuer_group + "|" + products.c.series).in_(group_series),
        )
    )
    if lock:
        q = q.with_for_update()
    return [dict(r) for r in session.execute(q).mappings()]


def _match(raw: dict[str, Any], key: str | None, rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    by_key = {r["key"]: r for r in rows}
    if key and key in by_key:
        return by_key[key]
    if raw.get("isin"):
        isin = str(raw["isin"]).strip().upper()
        for r in rows:
            if r["isin"] == isin:
                return r
    if raw.get("issuer_group") and raw.get("series") and not raw.get("key"):
        gs = f"{str(raw['issuer_group']).strip()}|{str(raw['series']).strip()}".lower()
        for r in rows:
            if f"{r['issuer_group']}|{r['series']}".lower() == gs:
                return r
    return None


def evaluate(session: Session, envelope: dict[str, Any], *, lock: bool = False) -> list[Outcome]:
    """Validate every item and compare it with the stored card. Writes nothing."""
    mode = envelope.get("mode", "upsert")
    items = envelope.get("products") or []
    rows = _prefetch(session, items, lock=lock)
    seen: dict[str, int] = {}
    out: list[Outcome] = []
    for i, raw in enumerate(items):
        if not isinstance(raw, dict):
            out.append(Outcome(i, "error", errors=[{"loc": "(карточка)", "msg": "элемент списка products должен быть объектом"}]))
            continue
        key = locate_key(raw)
        existing = _match(raw, key, rows)
        if existing is not None and mode == "merge":
            merged = deep_merge(existing["data"], raw)
        else:
            merged = dict(raw)
            if existing is not None:
                for f in UI_OWNED_FIELDS:
                    if f not in raw and f in existing["data"]:
                        merged[f] = existing["data"][f]
        if existing is not None and "key" not in raw:
            merged["key"] = existing["key"]  # matched by ISIN or series: keep the stored key stable
        o = Outcome(i, "error", key=key, series=raw.get("series"), existing=existing)
        try:
            card = ProductIn.model_validate(merged)
        except ValidationError as exc:
            o.errors = humanize_errors(exc)
            if existing is not None and mode == "merge":
                o.errors.insert(0, {"loc": "(карточка)", "msg": "после слияния с сохранённой карточкой"})
            out.append(o)
            continue
        enrich_underlyings(card)
        o.card, o.key, o.series = card, card.key, card.series
        if card.key in seen:
            o.errors = [{"loc": "key", "msg": f"ключ «{card.key}» уже встречался в этом файле (элемент {seen[card.key] + 1})"}]
            out.append(o)
            continue
        seen[card.key] = i
        o.data = card_json(card)
        if existing is None:
            o.action = "create"
        else:
            o.product_id = existing["id"]
            o.changes = card_diff(existing["data"], o.data)
            if existing["deleted_at"] is not None:
                o.action = "update"
                o.changes = {"(восстановление)": {"old": "удалена", "new": "активна"}, **o.changes}
            else:
                o.action = "update" if o.changes else "unchanged"
                if not o.changes:
                    o.changes = None
        out.append(o)
    return out


def preview(session: Session, envelope: ImportIn) -> dict[str, Any]:
    outcomes = evaluate(session, envelope.model_dump(mode="json"))
    return {**summarize(outcomes), "items": [o.public() for o in outcomes]}


def _title(card: ProductIn) -> str:
    return f"{card.issuer_group} {card.series}" + (f" «{card.name}»" if card.name and card.name not in card.series else "")


def write_outcome(session: Session, o: Outcome, actor: Principal, import_id: uuid.UUID | None) -> None:
    assert o.card is not None and o.data is not None
    cols = columns(o.card)
    now = datetime.now(timezone.utc)
    changes = o.changes or {}
    audit_changes = dict(list(changes.items())[:MAX_AUDIT_FIELDS])
    if o.action == "create":
        pid = uuid.uuid4()
        session.execute(
            insert(products).values(
                id=pid, **cols, data=o.data, version=1, last_import_id=import_id,
                created_at=now, created_by=actor.username, updated_at=now, updated_by=actor.username,
            )
        )
        session.execute(
            insert(product_revisions).values(
                product_id=pid, version=1, action="create", data=o.data, import_id=import_id, changed_by=actor.username,
            )
        )
        o.product_id = pid
        audit.record(
            session, actor=actor, entity_type="product", entity_id=str(pid), action="product_create",
            summary=f"Добавлен продукт {_title(o.card)}" + (" (загрузка)" if import_id else ""),
        )
    elif o.action == "update":
        assert o.existing is not None
        version = o.existing["version"] + 1
        session.execute(
            update(products).where(products.c.id == o.existing["id"]).values(
                **cols, data=o.data, version=version, last_import_id=import_id,
                updated_at=now, updated_by=actor.username, deleted_at=None, deleted_by=None,
            )
        )
        session.execute(
            insert(product_revisions).values(
                product_id=o.existing["id"], version=version, action="update", data=o.data, changes=changes,
                import_id=import_id, changed_by=actor.username,
            )
        )
        audit.record(
            session, actor=actor, entity_type="product", entity_id=str(o.existing["id"]), action="product_update",
            summary=f"Обновлён продукт {_title(o.card)}: изменено полей — {len(changes)}",
            changes=audit_changes,
        )


def run_import(session: Session, import_id: uuid.UUID) -> dict[str, Any]:
    return batches.run_import(
        session, import_id, imports=imports, audit=audit, schema=ImportIn, evaluate=evaluate, write_outcome=write_outcome,
    )


def fail_import(session: Session, import_id: uuid.UUID, error: str) -> None:
    batches.fail_import(session, import_id, error, imports=imports)
