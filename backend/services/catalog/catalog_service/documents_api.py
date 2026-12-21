"""Product documents (passport / KID, presentation, issue decision …) stored on a volume, deduplicated by SHA-256."""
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
from .models import documents, products

router = APIRouter(tags=["documents"])
audit = AuditLog("catalog")


def guess_kind(name: str) -> str:
    low = name.lower()
    for pattern, kind in (
        (r"паспорт|ключевая информация|кид|kid", "passport"),
        (r"презентац|обзор", "presentation"),
        (r"ключевые условия|ключевых условиях", "key_terms"),
        (r"решение о выпуске", "issue_decision"),
        (r"условия размещения|условия досрочного", "placement_terms"),
        (r"сообщени|начале размещения|завершение размещения|цена размещения|раскрыт|дате начала", "disclosure"),
    ):
        if re.search(pattern, low):
            return kind
    return "other"


@router.post("/products/{product_id}/documents", status_code=201, summary="Прикрепить документ к выпуску")
async def upload_document(
    request: Request,
    product_id: uuid.UUID,
    file: UploadFile = File(...),
    kind: str | None = Form(None, description="Вид документа (код); по умолчанию — по имени файла"),
    title: str | None = Form(None, max_length=300),
    source_url: str | None = Form(None, max_length=2000),
    session: Session = Depends(get_session),
    user: Principal = Depends(require_operator),
):
    product = session.execute(
        select(products.c.id, products.c.issuer_group, products.c.series).where(
            products.c.id == product_id, products.c.deleted_at.is_(None)
        )
    ).first()
    if product is None:
        raise NotFound("Продукт не найден")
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

    digest, size = await store_file(request, file, session, documents, documents.c.product_id == product_id)

    doc_id = uuid.uuid4()
    doc_title = (title or os.path.splitext(filename)[0]).strip()[:300]
    session.execute(
        insert(documents).values(
            id=doc_id, product_id=product_id, kind=kind, title=doc_title, filename=filename,
            content_type=ALLOWED[ext], size=size, sha256=digest, source_url=source_url, uploaded_by=user.username,
        )
    )
    audit.record(
        session, actor=user, entity_type="product", entity_id=str(product_id), action="document_add",
        summary=f"Прикреплён документ «{doc_title}» к продукту {product.issuer_group} {product.series}",
    )
    session.commit()
    row = session.execute(select(documents).where(documents.c.id == doc_id)).mappings().one()
    return jsonable_encoder(dict(row))


@router.get("/products/{product_id}/documents", summary="Документы выпуска")
def list_documents(product_id: uuid.UUID, session: Session = Depends(get_session), _: Principal = Depends(require_viewer)):
    rows = session.execute(
        select(documents).where(documents.c.product_id == product_id).order_by(documents.c.kind, documents.c.title)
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
        session, actor=user, entity_type="product", entity_id=str(row["product_id"]), action="document_delete",
        summary=f"Откреплён документ «{row['title']}»",
    )
    session.commit()
    if not still_used:
        unlink_file(request, row["sha256"])
    return {"status": "deleted"}
