"""Uploads of ``pfm.funds.v1``: evaluation (preview / dry run) and application (background task).

Every item is validated on its own: one bad card does not reject the others. An application runs in
one transaction (each card in its own savepoint), writes a revision per changed card and an audit record.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError
from sqlalchemy import delete, insert, or_, select, update
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal
from spm_common import imports as batches
from spm_common.imports import MAX_AUDIT_FIELDS, humanize_errors, summarize

from . import reference as ref
from .models import fund_periods, fund_revisions, funds, imports
from .normalize import UI_OWNED_FIELDS, card_diff, card_json, columns, deep_merge, locate_key, name_key, period_rows
from .schemas import FundIn, ImportIn

audit = AuditLog("funds")

@dataclass
class Outcome:
    index: int
    action: str  # create | update | unchanged | error
    key: str | None = None
    name: str | None = None
    fund_id: uuid.UUID | None = None
    errors: list[dict[str, Any]] = field(default_factory=list)
    changes: dict[str, Any] | None = None
    card: FundIn | None = None
    data: dict[str, Any] | None = None
    existing: dict[str, Any] | None = None

    def public(self) -> dict[str, Any]:
        return {
            "index": self.index, "key": self.key, "name": self.name, "action": self.action,
            "fund_id": str(self.fund_id) if self.fund_id else None,
            "removed_periods": sorted(
                set(self.existing["data"].get("periods", {})) - set(self.data.get("periods", {}))
            ) if self.action == "update" and self.existing and self.data else [],
            "errors": self.errors, "changes": self.changes,
        }


def _int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _prefetch(session: Session, items: list[Any], *, lock: bool) -> list[dict[str, Any]]:
    keys, ids, regs, isins, names = set(), set(), set(), set(), set()
    for raw in items:
        if not isinstance(raw, dict):
            continue
        if k := locate_key(raw):
            keys.add(k)
        if (i := _int(raw.get("investfunds_id"))) is not None:
            ids.add(i)
        if raw.get("reg_number"):
            regs.add(str(raw["reg_number"]).strip())
        if raw.get("isin"):
            isins.add(str(raw["isin"]).strip().upper())
        if raw.get("management_company") and raw.get("name"):
            names.add(name_key(str(raw["management_company"]), str(raw["name"])))
    if not (keys or ids or regs or isins or names):
        return []
    q = select(
        funds.c.id, funds.c.key, funds.c.name_key, funds.c.investfunds_id, funds.c.reg_number, funds.c.isin,
        funds.c.data, funds.c.version, funds.c.deleted_at,
    ).where(
        or_(
            funds.c.key.in_(keys),
            funds.c.investfunds_id.in_(ids),
            funds.c.reg_number.in_(regs),
            funds.c.isin.in_(isins),
            funds.c.name_key.in_(names),
        )
    )
    if lock:
        q = q.with_for_update()
    return [dict(r) for r in session.execute(q).mappings()]


def _match(raw: dict[str, Any], key: str | None, rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Stored card of an upload item: by key, then investfunds number, registration number, ISIN,
    and – when the item has no explicit key – by «УК|название»."""
    identifiers = {
        "investfunds_id": _int(raw.get("investfunds_id")),
        "reg_number": str(raw.get("reg_number") or "").strip(),
        "isin": str(raw.get("isin") or "").strip().upper(),
    }
    # A generated «УК|название» is not a unique identifier across fund types.
    strong_key = key if raw.get("key") or identifiers["investfunds_id"] or identifiers["reg_number"] else None
    direct = [
        r for r in rows if r["key"] == strong_key or any(v and r[k] == v for k, v in identifiers.items())
    ]
    if len(direct) > 1:
        raise ValueError("идентификаторы указывают на разные карточки. Проверьте ключ, Investfunds, номер правил и ISIN")
    if direct:
        return direct[0]
    if raw.get("management_company") and raw.get("name") and not raw.get("key"):
        nk = name_key(str(raw["management_company"]), str(raw["name"]))
        kind = ref.resolve("fund_type", str(raw["fund_type"])) if raw.get("fund_type") else None
        matches = [
            r for r in rows if r["name_key"] == nk
            and (not kind or kind == r["data"]["fund_type"])
            and not any(v and r[k] and v != r[k] for k, v in identifiers.items())
        ]
        if len(matches) > 1:
            raise ValueError("для этой УК и названия найдено несколько фондов. Укажите ключ или идентификатор")
        if not matches and any(r["key"] == key for r in rows):
            raise ValueError("ключ по названию уже занят другим фондом. Укажите уникальный ключ или номер Investfunds")
        return matches[0] if matches else None
    return None


def evaluate(session: Session, envelope: dict[str, Any], *, lock: bool = False) -> list[Outcome]:
    """Validate every item and compare it with the stored card. Writes nothing."""
    mode = envelope.get("mode", "upsert")
    items = envelope.get("funds") or []
    rows = _prefetch(session, items, lock=lock)
    seen: dict[str, int] = {}
    out: list[Outcome] = []
    for i, raw in enumerate(items):
        if not isinstance(raw, dict):
            out.append(Outcome(i, "error", errors=[{"loc": "(карточка)", "msg": "элемент списка funds должен быть объектом"}]))
            continue
        key = locate_key(raw)
        try:
            existing = _match(raw, key, rows)
            if existing:
                # A previous name-only merge may have changed the number behind a stable key.
                stored_key = existing["key"]
                stored_id = existing["investfunds_id"]
                if stored_id and stored_key.startswith("investfunds:") and stored_key != f"investfunds:{stored_id}":
                    raise ValueError(f"ключ «{stored_key}» не соответствует Investfunds {stored_id}. Проверьте историю карточки")
                if stored_id and raw.get("investfunds_id") and stored_id != _int(raw["investfunds_id"]):
                    raise ValueError(f"номер Investfunds отличается от номера в карточке «{stored_key}»")
        except ValueError as exc:
            out.append(Outcome(i, "error", key=key, name=raw.get("name"), errors=[{"loc": "key", "msg": str(exc)}]))
            continue
        if existing is not None and mode == "merge":
            merged = deep_merge(existing["data"], raw)
        else:
            merged = dict(raw)
            if existing is not None:
                for f in UI_OWNED_FIELDS:
                    if f not in raw and f in existing["data"]:
                        merged[f] = existing["data"][f]
        if existing is not None and "key" not in raw:
            merged["key"] = existing["key"]  # matched by number or name: keep the stored key stable
        o = Outcome(i, "error", key=key, name=raw.get("name"), existing=existing)
        try:
            card = FundIn.model_validate(merged)
        except ValidationError as exc:
            o.errors = humanize_errors(exc)
            if existing is not None and mode == "merge":
                o.errors.insert(0, {"loc": "(карточка)", "msg": "после слияния с сохранённой карточкой"})
            out.append(o)
            continue
        o.card, o.key, o.name = card, card.key, card.name
        if card.key in seen:
            o.errors = [{"loc": "key", "msg": f"ключ «{card.key}» уже встречался в этом файле (элемент {seen[card.key] + 1})"}]
            out.append(o)
            continue
        seen[card.key] = i
        o.data = card_json(card)
        if existing is None:
            o.action = "create"
        else:
            o.fund_id = existing["id"]
            o.changes = card_diff(existing["data"], o.data)
            if existing["deleted_at"] is not None:
                o.action = "update"
                o.changes = {"(восстановление)": {"old": "удалён", "new": "активен"}, **o.changes}
            else:
                o.action = "update" if o.changes else "unchanged"
                if not o.changes:
                    o.changes = None
        out.append(o)
    return out


def preview(session: Session, envelope: ImportIn) -> dict[str, Any]:
    outcomes = evaluate(session, envelope.model_dump(mode="json"))
    return {**summarize(outcomes), "items": [o.public() for o in outcomes]}


def title(card: FundIn) -> str:
    return f"«{card.name}» ({card.management_company})"


def replace_periods(session: Session, fund_id: uuid.UUID, card: FundIn) -> None:
    session.execute(delete(fund_periods).where(fund_periods.c.fund_id == fund_id))
    rows = period_rows(card)
    if rows:
        session.execute(insert(fund_periods), [{**r, "fund_id": fund_id} for r in rows])


def write_outcome(session: Session, o: Outcome, actor: Principal, import_id: uuid.UUID | None) -> None:
    assert o.card is not None and o.data is not None
    cols = columns(o.card)
    now = datetime.now(timezone.utc)
    changes = o.changes or {}
    audit_changes = dict(list(changes.items())[:MAX_AUDIT_FIELDS])
    if o.action == "create":
        fid = uuid.uuid4()
        session.execute(
            insert(funds).values(
                id=fid, **cols, data=o.data, version=1, last_import_id=import_id,
                created_at=now, created_by=actor.username, updated_at=now, updated_by=actor.username,
            )
        )
        replace_periods(session, fid, o.card)
        session.execute(
            insert(fund_revisions).values(
                fund_id=fid, version=1, action="create", data=o.data, import_id=import_id, changed_by=actor.username,
            )
        )
        o.fund_id = fid
        audit.record(
            session, actor=actor, entity_type="fund", entity_id=str(fid), action="fund_create",
            summary=f"Добавлен фонд {title(o.card)}" + (" (загрузка)" if import_id else ""),
        )
    elif o.action == "update":
        assert o.existing is not None
        version = o.existing["version"] + 1
        session.execute(
            update(funds).where(funds.c.id == o.existing["id"]).values(
                **cols, data=o.data, version=version, last_import_id=import_id,
                updated_at=now, updated_by=actor.username, deleted_at=None, deleted_by=None,
            )
        )
        replace_periods(session, o.existing["id"], o.card)
        session.execute(
            insert(fund_revisions).values(
                fund_id=o.existing["id"], version=version, action="update", data=o.data, changes=changes,
                import_id=import_id, changed_by=actor.username,
            )
        )
        audit.record(
            session, actor=actor, entity_type="fund", entity_id=str(o.existing["id"]), action="fund_update",
            summary=f"Обновлён фонд {title(o.card)}: изменено полей – {len(changes)}",
            changes=audit_changes,
        )


def run_import(session: Session, import_id: uuid.UUID) -> dict[str, Any]:
    return batches.run_import(
        session, import_id, imports=imports, audit=audit, schema=ImportIn, evaluate=evaluate, write_outcome=write_outcome,
    )


def fail_import(session: Session, import_id: uuid.UUID, error: str) -> None:
    batches.fail_import(session, import_id, error, imports=imports)
