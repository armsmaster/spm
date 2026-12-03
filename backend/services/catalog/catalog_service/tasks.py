"""Background tasks of the catalog (queue ``catalog``), run by ``python -m catalog_service.worker``.

* catalog.process_import  — apply an upload (queued by POST /imports);
* catalog.refresh_statuses — daily: issues past maturity become «Погашен», planned issues whose placement
  started become «Идёт размещение»;
* catalog.data_quality    — weekly: cards with missing key figures (for the operators' to-do list).
"""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import insert, select, update

from spm_common.audit import AuditLog
from spm_common.tasks import TaskContext, TaskRegistry

from . import importer
from .models import product_revisions, products

registry = TaskRegistry("catalog")
audit = AuditLog("catalog")


@registry.task(
    "catalog.process_import",
    title="Обработка загрузки выпусков",
    description="Проверяет каждую карточку из загруженного JSON и записывает новые и изменённые выпуски.",
)
def process_import(ctx: TaskContext) -> dict[str, Any]:
    import_id = uuid.UUID(ctx.params["import_id"])
    with ctx.session_factory() as session:
        try:
            return importer.run_import(session, import_id)
        except Exception as exc:
            importer.fail_import(session, import_id, f"{type(exc).__name__}: {exc}")
            raise


def _set_status(session, row, new_status: str, actor, reason: str) -> None:
    data = {**row["data"], "status": new_status}
    version = row["version"] + 1
    session.execute(
        update(products).where(products.c.id == row["id"]).values(
            status=new_status, data=data, version=version, updated_at=datetime.now(timezone.utc), updated_by=actor.username,
        )
    )
    changes = {"status": {"old": row["status"], "new": new_status}}
    session.execute(
        insert(product_revisions).values(
            product_id=row["id"], version=version, action="update", data=data, changes=changes, changed_by=actor.username,
        )
    )
    audit.record(
        session, actor=actor, entity_type="product", entity_id=str(row["id"]), action="product_status",
        summary=f"Статус {row['issuer_group']} {row['series']}: {reason}", changes=changes,
    )


@registry.task(
    "catalog.refresh_statuses",
    title="Обновление статусов выпусков",
    description="Погашенные по сроку выпуски переводятся в «Погашен», начавшие размещение — в «Идёт размещение».",
    default_schedule="15 6 * * *",
)
def refresh_statuses(ctx: TaskContext) -> dict[str, Any]:
    today = date.today()
    counts: Counter = Counter()
    with ctx.session_factory() as session:
        rows = session.execute(
            select(products.c.id, products.c.issuer_group, products.c.series, products.c.status, products.c.data,
                   products.c.version, products.c.placement_date, products.c.maturity_date)
            .where(products.c.deleted_at.is_(None), products.c.status.in_(("planned", "placing", "outstanding", "otc_active")))
            .with_for_update()
        ).mappings().all()
        for r in rows:
            if r["maturity_date"] and r["maturity_date"] < today:
                _set_status(session, r, "redeemed", ctx.actor, f"погашен {r['maturity_date']:%d.%m.%Y}")
                counts["redeemed"] += 1
            elif r["status"] == "planned" and r["placement_date"] and r["placement_date"] <= today:
                _set_status(session, r, "placing", ctx.actor, f"размещение с {r['placement_date']:%d.%m.%Y}")
                counts["placing"] += 1
        session.commit()
    ctx.log.info("Statuses refreshed: %s", dict(counts))
    return {"checked": len(rows), "redeemed": counts["redeemed"], "placing": counts["placing"]}


CHECKS = [
    ("isin", "нет ISIN у биржевого выпуска", lambda r: not r["isin"] and r["legal_form"] in ("structured_bond", "bond_structured_income")),
    ("placement_date", "нет даты размещения", lambda r: r["placement_date"] is None),
    ("maturity_date", "нет даты погашения", lambda r: r["maturity_date"] is None),
    ("target_yield_pa", "нет ориентира дохода", lambda r: r["target_yield_pa"] is None),
    ("issue_price_pct", "нет цены размещения", lambda r: r["issue_price_pct"] is None),
    ("risk_rating", "нет риск-рейтинга", lambda r: r["risk_rating"] is None),
    ("underlying_codes", "не определены базовые активы", lambda r: not r["underlying_codes"]),
    ("protection_type", "защита не раскрыта", lambda r: r["protection_type"] == "undisclosed"),
    ("product_type", "вид продукта не определён", lambda r: r["product_type"] == "undisclosed"),
]


@registry.task(
    "catalog.data_quality",
    title="Проверка полноты карточек",
    description="Находит действующие выпуски без ключевых цифр (ориентир дохода, даты, цена, риск-рейтинг …).",
    default_schedule="0 7 * * 1",
)
def data_quality(ctx: TaskContext) -> dict[str, Any]:
    today = date.today()
    with ctx.session_factory() as session:
        rows = session.execute(
            select(products.c.id, products.c.issuer_group, products.c.series, products.c.isin, products.c.legal_form,
                   products.c.placement_date, products.c.maturity_date, products.c.target_yield_pa,
                   products.c.issue_price_pct, products.c.risk_rating, products.c.underlying_codes,
                   products.c.protection_type, products.c.product_type, products.c.status)
            .where(products.c.deleted_at.is_(None), products.c.status.in_(("planned", "placing", "outstanding", "otc_active")),
                   (products.c.maturity_date.is_(None)) | (products.c.maturity_date >= today))
        ).mappings().all()
    by_check: Counter = Counter()
    worst: list[dict[str, Any]] = []
    for r in rows:
        missing = [title for code, title, check in CHECKS if check(r)]
        for code, title, check in CHECKS:
            if check(r):
                by_check[title] += 1
        if missing:
            worst.append({"id": str(r["id"]), "product": f"{r['issuer_group']} {r['series']}", "missing": missing})
    worst.sort(key=lambda x: -len(x["missing"]))
    complete = len(rows) - len(worst)
    return {
        "active_products": len(rows),
        "complete": complete,
        "completeness_pct": round(complete / len(rows) * 100, 1) if rows else None,
        "issues": dict(by_check.most_common()),
        "products": worst[:100],
    }
