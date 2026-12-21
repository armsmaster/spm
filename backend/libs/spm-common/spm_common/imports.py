"""Transaction and row-level error handling shared by catalog and funds imports."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .auth import AUTH_SESSION, AUTH_TOKEN, Principal

MAX_AUDIT_FIELDS = 60

_MESSAGES = {
    "missing": "обязательное поле",
    "extra_forbidden": "неизвестное поле (проверьте написание; свои атрибуты кладите в extra)",
    "float_parsing": "ожидается число (дробная часть через точку)",
    "float_type": "ожидается число",
    "int_parsing": "ожидается целое число",
    "int_type": "ожидается целое число",
    "int_from_float": "ожидается целое число",
    "bool_parsing": "ожидается true или false",
    "bool_type": "ожидается true или false",
    "date_from_datetime_parsing": "ожидается дата в формате ГГГГ-ММ-ДД",
    "date_parsing": "ожидается дата в формате ГГГГ-ММ-ДД",
    "date_type": "ожидается дата в формате ГГГГ-ММ-ДД",
    "string_type": "ожидается строка",
    "string_too_short": "пустая строка",
    "string_too_long": "слишком длинная строка",
    "too_long": "слишком много элементов",
    "list_type": "ожидается список",
    "dict_type": "ожидается объект",
    "model_type": "ожидается объект",
    "greater_than": "значение меньше допустимого",
    "greater_than_equal": "значение меньше допустимого",
    "less_than_equal": "значение больше допустимого",
    "literal_error": "недопустимое значение",
}


def humanize_errors(exc: ValidationError) -> list[dict[str, Any]]:
    out = []
    for e in exc.errors(include_url=False):
        loc = ".".join(str(x) for x in e["loc"])
        if e["type"] == "value_error":
            msg = str(e.get("ctx", {}).get("error") or e["msg"]).removeprefix("Value error, ")
        else:
            msg = _MESSAGES.get(e["type"], e["msg"])
        item = {"loc": loc or "(карточка)", "msg": msg}
        if e["type"] not in ("missing",) and "input" in e and not isinstance(e["input"], (dict, list)):
            item["input"] = e["input"]
        out.append(item)
    return out


class Outcome(Protocol):
    action: str
    changes: dict[str, Any] | None
    errors: list[dict[str, Any]]

    def public(self) -> dict[str, Any]: ...


def summarize(outcomes: list[Outcome]) -> dict[str, int]:
    c = {"total": len(outcomes), "created": 0, "updated": 0, "unchanged": 0, "errors": 0}
    for o in outcomes:
        c[{"create": "created", "update": "updated", "unchanged": "unchanged", "error": "errors"}[o.action]] += 1
    return c


def import_actor(row: dict[str, Any]) -> Principal:
    return Principal(
        sub=row["created_by_id"], username=row["created_by"],
        auth_method=AUTH_TOKEN if row["channel"] == "api" else AUTH_SESSION, token_name=row.get("token_name"),
    )


def run_import(
    session: Session, import_id: uuid.UUID, *, imports, audit, schema, evaluate: Callable, write_outcome: Callable,
) -> dict[str, Any]:
    """Apply a stored upload (called by the worker). Returns the counters."""
    row = session.execute(select(imports).where(imports.c.id == import_id).with_for_update()).mappings().one()
    if row["status"] not in ("queued", "running"):
        return {"skipped": f"загрузка уже обработана (статус {row['status']})"}
    session.execute(
        update(imports).where(imports.c.id == import_id).values(status="running", started_at=datetime.now(timezone.utc))
    )
    session.commit()

    actor = import_actor(dict(row))
    envelope = schema.model_validate(row["payload"]).model_dump(mode="json")
    outcomes = evaluate(session, envelope, lock=True)
    for o in outcomes:
        if o.action not in ("create", "update"):
            continue
        try:
            with session.begin_nested():
                write_outcome(session, o, actor, import_id)
        except Exception as exc:  # noqa: BLE001 - one card must not break the whole upload
            o.action, o.changes = "error", None
            o.errors = [{"loc": "(запись)", "msg": f"ошибка записи в базу: {type(exc).__name__}: {str(exc)[:300]}"}]
    counts = summarize(outcomes)
    if counts["errors"] == 0:
        status = "succeeded"
    elif counts["errors"] == counts["total"]:
        status = "failed"
    else:
        status = "partial"
    session.execute(
        update(imports).where(imports.c.id == import_id).values(
            status=status, finished_at=datetime.now(timezone.utc), result=[o.public() for o in outcomes], **counts,
        )
    )
    audit.record(
        session, actor=actor, entity_type="import", entity_id=str(import_id), action="import_apply",
        summary=(
            f"Загрузка {row['filename'] or row['source'] or str(import_id)[:8]}: новых {counts['created']}, "
            f"обновлено {counts['updated']}, без изменений {counts['unchanged']}, с ошибками {counts['errors']}"
        ),
    )
    session.commit()
    return {**counts, "status": status, "import_id": str(import_id)}


def fail_import(session: Session, import_id: uuid.UUID, error: str, *, imports) -> None:
    session.rollback()
    session.execute(
        update(imports).where(imports.c.id == import_id, imports.c.status.in_(("queued", "running"))).values(
            status="failed", finished_at=datetime.now(timezone.utc), error=error[:4000],
        )
    )
    session.commit()
