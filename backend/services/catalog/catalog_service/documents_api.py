"""Product documents (passport / KID, presentation, issue decision …) stored on a volume, deduplicated by SHA-256."""
from __future__ import annotations

import hashlib
import mimetypes
import os
import re
import tempfile
import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from spm_common.audit import AuditLog
from spm_common.auth import Principal, require_operator, require_viewer
from spm_common.db import get_session
from spm_common.errors import AppError, Conflict, NotFound

from . import reference as ref
from .models import documents, products

router = APIRouter(tags=["documents"])
audit = AuditLog("catalog")

ALLOWED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".html": "text/html",
    ".htm": "text/html",
}
# shown in the browser; everything else is downloaded
INLINE = {"application/pdf", "image/png", "image/jpeg"}


def _root(request: Request) -> Path:
    return Path(request.app.state.settings.documents_dir)


def _blob_path(root: Path, sha: str) -> Path:
    return root / sha[:2] / sha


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

    limit = request.app.state.settings.max_document_mb * 1024 * 1024
    root = _root(request)
    root.mkdir(parents=True, exist_ok=True)
    sha, size = hashlib.sha256(), 0
    fd, tmp_name = tempfile.mkstemp(dir=root, prefix=".upload-")
    try:
        with os.fdopen(fd, "wb") as tmp:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise AppError(f"Файл больше {request.app.state.settings.max_document_mb} МБ")
                sha.update(chunk)
                tmp.write(chunk)
        if size == 0:
            raise AppError("Пустой файл")
        digest = sha.hexdigest()
        exists = session.scalar(
            select(func.count()).select_from(documents).where(documents.c.product_id == product_id, documents.c.sha256 == digest)
        )
        if exists:
            raise Conflict("Этот файл уже прикреплён к выпуску")
        target = _blob_path(root, digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            os.replace(tmp_name, target)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)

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
    path = _blob_path(_root(request), row["sha256"])
    if not path.exists():
        raise NotFound("Файл документа отсутствует в хранилище")
    disposition = "inline" if inline and row["content_type"] in INLINE else "attachment"
    ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", row["filename"]) or "document"
    return FileResponse(
        path,
        media_type=row["content_type"] if disposition == "inline" else (mimetypes.guess_type(row["filename"])[0] or row["content_type"]),
        headers={
            "Content-Disposition": f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(row['filename'])}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
            "Cache-Control": "private, max-age=3600",
        },
    )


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
        try:
            _blob_path(_root(request), row["sha256"]).unlink(missing_ok=True)
        except OSError:
            pass
    return {"status": "deleted"}
