"""Uploads of fund cards: JSON through the API (automation with a personal token) or a file in the UI.

POST /imports/preview        – dry run: what will be created / changed, errors per card (nothing is written);
POST /imports                – stores the upload and queues the background task ``funds.process_import``;
                               ``?wait=N`` waits up to N seconds for the result (handy for scripts);
GET  /imports[/{id}]         – history and per-card results;
POST /imports/convert-excel  – the analysts' Excel «Монитор ОПИФ» → JSON of an upload.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal, require_operator, require_viewer
from spm_common.db import get_session
from spm_common.errors import AppError, NotFound
from spm_common.tasks import Trigger, enqueue

from . import importer
from .import_format import format_payload
from .models import imports
from .schemas import ImportIn, ImportOut, ImportPage, ImportPreview

router = APIRouter(tags=["imports"])
audit = AuditLog("funds")

QUEUE = "funds"
TASK_PROCESS_IMPORT = "funds.process_import"
MAX_EXCEL_MB = 20

SUMMARY_COLUMNS = [c for c in imports.c if c.name not in ("payload", "result")]


@router.get("/imports/format", summary="Описание формата загрузки, JSON Schema и пример")
def import_format(_: Principal = Depends(require_viewer)):
    return format_payload()


@router.post("/imports/preview", response_model=ImportPreview, summary="Проверка загрузки без записи")
def preview_import(body: ImportIn, session: Session = Depends(get_session), _: Principal = Depends(require_operator)):
    return importer.preview(session, body)


def _out(row: dict[str, Any], *, with_items: bool = False) -> ImportOut:
    data = {k: row.get(k) for k in ImportOut.model_fields if k != "items"}
    out = ImportOut(**data)
    if with_items:
        out.items = row.get("result") or []
    return out


def _load(session: Session, import_id: uuid.UUID, *, full: bool = False) -> dict[str, Any]:
    cols = list(imports.c) if full else [*SUMMARY_COLUMNS, imports.c.result]
    row = session.execute(select(*cols).where(imports.c.id == import_id)).mappings().first()
    if row is None:
        raise NotFound("Загрузка не найдена")
    return dict(row)


@router.post("/imports", response_model=ImportOut, status_code=202, summary="Загрузить карточки фондов (фоновая задача)")
async def create_import(
    request: Request,
    body: ImportIn,
    filename: str | None = Query(None, max_length=300, description="Имя исходного файла (для истории)"),
    wait: int = Query(0, ge=0, le=60, description="Подождать результат до N секунд"),
    user: Principal = Depends(require_operator),
):
    db = request.app.state.db

    def store() -> uuid.UUID:
        with db.session() as session:
            import_id = uuid.uuid4()
            payload = body.model_dump(mode="json")
            session.execute(
                insert(imports).values(
                    id=import_id, created_by=user.username, created_by_id=user.sub,
                    channel="api" if user.via_token else "ui", token_name=user.token_name,
                    filename=filename, source=body.source, as_of=body.as_of, mode=body.mode, status="queued",
                    total=len(body.funds), payload=payload,
                )
            )
            run_id = enqueue(session, TASK_PROCESS_IMPORT, {"import_id": str(import_id)}, trigger=Trigger.USER,
                             created_by=user.username, queue=QUEUE)
            session.execute(update(imports).where(imports.c.id == import_id).values(task_run_id=run_id))
            audit.record(
                session, actor=user, entity_type="import", entity_id=str(import_id), action="import_create",
                summary=f"Загружен файл {filename or body.source or 'без имени'}: карточек – {len(body.funds)} "
                        f"(режим {body.mode})",
            )
            session.commit()
            return import_id

    import_id = await run_in_threadpool(store)

    def load() -> dict[str, Any]:
        with db.session() as session:
            return _load(session, import_id)

    row = await run_in_threadpool(load)
    waited = 0.0
    while wait and waited < wait and row["status"] in ("queued", "running"):
        await asyncio.sleep(0.5)
        waited += 0.5
        row = await run_in_threadpool(load)
    done = row["status"] not in ("queued", "running")
    return JSONResponse(
        status_code=200 if done else 202,
        content=jsonable_encoder(_out(row, with_items=done)),
    )


@router.get("/imports", response_model=ImportPage, summary="История загрузок")
def list_imports(
    status: str | None = None,
    created_by: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    conds = []
    if status:
        conds.append(imports.c.status == status)
    if created_by:
        conds.append(imports.c.created_by == created_by)
    total = session.scalar(select(func.count()).select_from(imports).where(*conds)) or 0
    rows = session.execute(
        select(*SUMMARY_COLUMNS).where(*conds).order_by(imports.c.created_at.desc()).limit(limit).offset(offset)
    ).mappings()
    return ImportPage(items=[_out(dict(r)) for r in rows], total=total)


@router.get("/imports/{import_id}", response_model=ImportOut, summary="Загрузка с результатом по каждой карточке")
def get_import(import_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    return _out(_load(session, import_id), with_items=True)


@router.get("/imports/{import_id}/payload", summary="Исходный JSON загрузки")
def get_import_payload(import_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_operator)):
    row = _load(session, import_id, full=True)
    content = json.dumps(row["payload"], ensure_ascii=False, indent=2)
    return Response(
        content.encode("utf-8"), media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="import-{str(import_id)[:8]}.json"'},
    )


@router.post("/imports/convert-excel", summary="Преобразовать мониторинг ОПИФ или БПИФ из Excel в JSON загрузки")
async def convert_excel(file: UploadFile = File(...), user: Principal = Depends(require_operator)):
    from .excel_monitor import convert_workbook

    content = await file.read(MAX_EXCEL_MB * 1024 * 1024 + 1)
    if len(content) > MAX_EXCEL_MB * 1024 * 1024:
        raise AppError(f"Файл больше {MAX_EXCEL_MB} МБ")
    if not content[:2] == b"PK":
        raise AppError("Ожидается файл Excel (.xlsx)")
    try:
        envelope, warnings = await run_in_threadpool(convert_workbook, content, file.filename)
    except ValueError as exc:
        raise AppError(str(exc)) from None
    return {"envelope": envelope, "warnings": warnings}
