"""Fund documents (KID, fund rules, presentation, reports …) stored on a volume, deduplicated by SHA-256."""
from __future__ import annotations

import os
import re
import uuid

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal, require_operator, require_viewer
from spm_common.db import get_session
from spm_common.documents import ALLOWED, download_file, store_file, unlink_file
from spm_common.errors import AppError, NotFound

from . import reference as ref
from .models import documents, funds

router = APIRouter(tags=["documents"])
audit = AuditLog("funds")


def guess_kind(name: str) -> str:
    low = name.lower()
    for pattern, kind in (
        (r"ключевой информационный|ключевая информация|\bкид\b|\bkid\b", "kid"),
        (r"правила доверительного|правила ду|\bпду\b|правила фонда", "rules"),
        (r"презентац", "presentation"),
        (r"отч[её]т|обзор|factsheet|комментарий управляющ", "report"),
        (r"выплат", "payouts"),
        (r"сообщени|раскрыт|сча на|справка", "disclosure"),
    ):
        if re.search(pattern, low):
            return kind
    return "other"


@router.post("/funds/{fund_id}/documents", status_code=201, summary="Прикрепить документ к фонду")
async def upload_document(
    request: Request,
    fund_id: uuid.UUID,
    file: UploadFile = File(...),
    kind: str | None = Form(None, description="Вид документа (код); по умолчанию – по имени файла"),
    title: str | None = Form(None, max_length=300),
    source_url: str | None = Form(None, max_length=2000),
    session: Session = Depends(get_session),
    user: Principal = Depends(require_operator),
):
    fund = session.execute(
        select(funds.c.id, funds.c.name, funds.c.management_company).where(
            funds.c.id == fund_id, funds.c.deleted_at.is_(None)
        )
    ).first()
    if fund is None:
        raise NotFound("Фонд не найден")
    filename = os.path.basename((file.filename or "document").replace("\\", "/"))[:200] or "document"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED:
        raise AppError(f"Недопустимый тип файла {ext or '(без расширения)'}; разрешены: {', '.join(sorted(ALLOWED))}")
    if kind:
        code = ref.resolve("document_kind", kind)
        if code is None:
            raise AppError(f"Неизвестный вид документа «{kind}»")
        kind = code
    else:
        kind = guess_kind(f"{title or ''} {filename}")
    if source_url and not re.match(r"^https?://", source_url, re.I):
        raise AppError("Ссылка на первоисточник должна начинаться с http:// или https://")

    digest, size = await store_file(request, file, session, documents, documents.c.fund_id == fund_id)

    doc_id = uuid.uuid4()
    doc_title = (title or os.path.splitext(filename)[0]).strip()[:300]
    session.execute(
        insert(documents).values(
            id=doc_id, fund_id=fund_id, kind=kind, title=doc_title, filename=filename,
            content_type=ALLOWED[ext], size=size, sha256=digest, source_url=source_url, uploaded_by=user.username,
        )
    )
    audit.record(
        session, actor=user, entity_type="fund", entity_id=str(fund_id), action="document_add",
        summary=f"Прикреплён документ «{doc_title}» к фонду «{fund.name}» ({fund.management_company})",
    )
    session.commit()
    row = session.execute(select(documents).where(documents.c.id == doc_id)).mappings().one()
    return jsonable_encoder(dict(row))


@router.get("/funds/{fund_id}/documents", summary="Документы фонда")
def list_documents(fund_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    rows = session.execute(
        select(documents).where(documents.c.fund_id == fund_id).order_by(documents.c.kind, documents.c.title)
    ).mappings().all()
    return jsonable_encoder([dict(r) for r in rows])


@router.get("/documents/{document_id}/download", summary="Скачать документ")
def download_document(
    request: Request,
    document_id: uuid.UUID,
    inline: bool = False,
    session: Session = Depends(get_session),
    _: Principal = Depends(require_viewer),
):
    row = session.execute(select(documents).where(documents.c.id == document_id)).mappings().first()
    if row is None:
        raise NotFound("Документ не найден")
    return download_file(request, row, inline)


@router.delete("/documents/{document_id}", summary="Открепить документ")
def delete_document(
    request: Request, document_id: uuid.UUID, session: Session = Depends(get_session), user: Principal = Depends(require_operator)
):
    row = session.execute(select(documents).where(documents.c.id == document_id)).mappings().first()
    if row is None:
        raise NotFound("Документ не найден")
    session.execute(delete(documents).where(documents.c.id == document_id))
    still_used = session.scalar(select(func.count()).select_from(documents).where(documents.c.sha256 == row["sha256"]))
    audit.record(
        session, actor=user, entity_type="fund", entity_id=str(row["fund_id"]), action="document_delete",
        summary=f"Откреплён документ «{row['title']}»",
    )
    session.commit()
    if not still_used:
        unlink_file(request, row["sha256"])
    return {"status": "deleted"}
