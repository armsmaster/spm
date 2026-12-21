"""File storage shared by business services, rooted at each service's own volume."""
from __future__ import annotations

import hashlib
import mimetypes
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi import Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from .errors import AppError, Conflict, NotFound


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


async def store_file(request: Request, file: UploadFile, session, documents, owner) -> tuple[str, int]:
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
            select(func.count()).select_from(documents).where(owner, documents.c.sha256 == digest)
        )
        if exists:
            raise Conflict("Этот файл уже прикреплён к карточке")
        target = _blob_path(root, digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            os.replace(tmp_name, target)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return digest, size


def download_file(request: Request, row, inline: bool) -> FileResponse:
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


def unlink_file(request: Request, digest: str) -> None:
    try:
        _blob_path(_root(request), digest).unlink(missing_ok=True)
    except OSError:
        pass
