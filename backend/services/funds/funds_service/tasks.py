"""Background tasks of the fund catalog (queue ``funds``), run by ``python -m funds_service.worker``.

* funds.process_import – apply an upload (queued by POST /imports);
* funds.data_quality   – weekly: funds with missing key figures and stale snapshots (operators' to-do list).
"""
from __future__ import annotations

import uuid
from collections import Counter
from typing import Any

from sqlalchemy import func, select

from spm_common.tasks import TaskContext, TaskRegistry

from . import importer
from .models import fund_periods, funds

registry = TaskRegistry("funds")


@registry.task(
    "funds.process_import",
    title="Обработка загрузки фондов",
    description="Проверяет каждую карточку из загруженного JSON и записывает новые и изменённые фонды.",
)
def process_import(ctx: TaskContext) -> dict[str, Any]:
    import_id = uuid.UUID(ctx.params["import_id"])
    with ctx.session_factory() as session:
        try:
            return importer.run_import(session, import_id)
        except Exception as exc:
            importer.fail_import(session, import_id, f"{type(exc).__name__}: {exc}")
            raise


CHECKS = [
    ("nav", "нет СЧА на дату среза", lambda r: r["nav_mln"] is None),
    ("as_of", "срез старше самого свежего", lambda r: r["as_of"] is not None and r["latest_as_of"] is not None
     and r["as_of"] < r["latest_as_of"]),
    ("ter", "нет TER", lambda r: r["ter_pct"] is None),
    ("fee", "нет вознаграждения УК", lambda r: r["management_fee_pct"] is None),
    ("12m", "нет доходности за 12 мес.", lambda r: r["ret_12m"] is None),
    ("12m_total", "нет доходности с учётом выплат за 12 мес.", lambda r: r["ret_12m"] is not None and r["tot_12m"] is None),
    ("flow", "нет притока за 12 мес.", lambda r: r["flow_12m"] is None),
    ("class", "класс активов не определён", lambda r: r["asset_class"] == "undisclosed"),
    ("payouts", "не указано, есть ли выплаты дохода", lambda r: r["payout_policy"] == "undisclosed"),
    ("uk_link", "ссылка на сайт УК не подтверждена", lambda r: r["uk_link_status"] == "unconfirmed"),
]


@registry.task(
    "funds.data_quality",
    title="Проверка полноты карточек фондов",
    description="Находит действующие фонды без ключевых цифр (СЧА, TER, доходность и приток за 12 мес.) и с устаревшим срезом.",
    default_schedule="0 7 * * 1",
)
def data_quality(ctx: TaskContext) -> dict[str, Any]:
    p12 = fund_periods.alias("p12")
    with ctx.session_factory() as session:
        latest = session.scalar(select(func.max(funds.c.as_of)).where(funds.c.deleted_at.is_(None)))
        rows = session.execute(
            select(
                funds.c.id, funds.c.name, funds.c.management_company, funds.c.nav_mln, funds.c.as_of,
                funds.c.ter_pct, funds.c.management_fee_pct, funds.c.asset_class, funds.c.payout_policy,
                funds.c.uk_link_status, p12.c.return_unit_pct.label("ret_12m"),
                p12.c.return_total_pct.label("tot_12m"), p12.c.flow_mln.label("flow_12m"),
            )
            .select_from(funds.outerjoin(p12, (p12.c.fund_id == funds.c.id) & (p12.c.code == "12M")))
            .where(funds.c.deleted_at.is_(None), funds.c.status.in_(("active", "forming")))
        ).mappings().all()
    by_check: Counter = Counter()
    worst: list[dict[str, Any]] = []
    for r in rows:
        r = {**r, "latest_as_of": latest}
        missing = [title for _, title, check in CHECKS if check(r)]
        by_check.update(missing)
        if missing:
            worst.append({"id": str(r["id"]), "fund": f"{r['name']} ({r['management_company']})", "missing": missing})
    worst.sort(key=lambda x: -len(x["missing"]))
    complete = len(rows) - len(worst)
    return {
        "active_funds": len(rows),
        "latest_as_of": latest.isoformat() if latest else None,
        "complete": complete,
        "completeness_pct": round(complete / len(rows) * 100, 1) if rows else None,
        "issues": dict(by_check.most_common()),
        "funds": worst[:100],
    }
