"""Attach product documents (passports, presentations, disclosures …) to catalog cards through the API.

The source is the "Документы по продуктам" archive (a .zip or an unpacked folder):

    <issuer>/<product folder>/<files>        e.g. АТОН/001Р-343 — RU000A10DVL5/Паспорт финансового инструмента.pdf
                                                  БКС/1057810 Финансовый гарант Купонный продукт/Паспорт продукта.pdf

A product folder is matched to a card by the ISIN in its name, otherwise by issuer + series
(the leading token of the folder name). "Источники.md" in a folder supplies the original URL of
each file ("- <file> — <url>") and is attached itself as a summary note. Folders without a card
and issuer-wide folders ("Общие программы") are reported and skipped.

Idempotent: files already attached to a card (same SHA-256) are skipped by the API (409).
Needs a personal access token with write scope (operator role): Профиль → Токены доступа (API).

    set SPM_TOKEN=spm_pat_...
    python scripts/upload_documents.py "Документы по продуктам.zip" --url http://localhost:8080
    python scripts/upload_documents.py docs_folder --dry-run

Standard library only.
"""

from __future__ import annotations

import argparse
import io
import json
import mimetypes
import os
import re
import sys
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ISIN_RE = re.compile(r"\bRU[0-9A-Z]{9}[0-9]\b")
SOURCE_LINE_RE = re.compile(r"^\s*-\s*(?P<name>[^\n]+?\.[A-Za-z0-9]{2,5})\s+—\s+(?P<url>https?://\S+)\s*$")
ALLOWED = {".pdf", ".docx", ".doc", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".txt", ".md", ".html", ".htm"}
SOURCES_FILE = "Источники.md"
SKIP_FOLDERS = {"Общие программы"}


@dataclass
class Folder:
    issuer: str
    name: str
    files: dict[str, bytes] = field(default_factory=dict)  # file name -> content


# ------------------------------------------------------------------ reading the source


def _zip_name(info: zipfile.ZipInfo) -> str:
    if info.flag_bits & 0x800:  # UTF-8 flag set: already decoded correctly
        return info.filename
    raw = info.filename.encode("cp437")
    for enc in ("utf-8", "cp866"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return info.filename


def read_source(path: str) -> list[Folder]:
    entries: list[tuple[str, bytes]] = []
    if os.path.isdir(path):
        for root, _, files in os.walk(path):
            for f in files:
                full = os.path.join(root, f)
                rel = os.path.relpath(full, path).replace(os.sep, "/")
                with open(full, "rb") as fh:
                    entries.append((rel, fh.read()))
    else:
        with zipfile.ZipFile(path) as zf:
            for info in zf.infolist():
                if not info.is_dir():
                    entries.append((_zip_name(info), zf.read(info)))

    # the archive may wrap everything in one top-level folder ("Документы по продуктам/АТОН/…")
    parts = [PurePosixPath(n).parts for n, _ in entries]
    strip = 0
    while (
        parts
        and all(len(p) > strip + 1 for p in parts)
        and len({p[strip] for p in parts}) == 1
        and any(len(p) >= strip + 4 for p in parts)
    ):
        strip += 1

    folders: dict[tuple[str, str], Folder] = {}
    for (name, data), p in zip(entries, parts):
        p = p[strip:]
        if len(p) < 3:
            continue  # root-level files (registry, coverage notes)
        issuer, product, fname = p[0], p[1], "/".join(p[2:])
        folders.setdefault((issuer, product), Folder(issuer, product)).files[fname] = data
    return sorted(folders.values(), key=lambda f: (f.issuer, f.name))


def parse_sources(md: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in md.splitlines():
        m = SOURCE_LINE_RE.match(line)
        if m:
            out[m.group("name").strip()] = m.group("url")
    return out


# ------------------------------------------------------------------ API


class Api:
    def __init__(self, base: str, token: str):
        self.headers = {"Authorization": f"Bearer {token}", "User-Agent": "spm-upload-documents/1.0"}
        parts = urlsplit(base.rstrip("/"))
        if parts.hostname == "localhost":
            # The gateway answers only its public host, so keep Host: localhost[:port], but connect to
            # 127.0.0.1 directly: on Windows "localhost" tries ::1 first and every request waits ~2 s.
            self.headers["Host"] = parts.netloc
            parts = parts._replace(netloc=parts.netloc.replace("localhost", "127.0.0.1", 1))
        self.base = urlunsplit(parts) + "/api/catalog"

    def _call(self, method: str, path: str, body: bytes | None = None, content_type: str | None = None):
        headers = dict(self.headers)
        if content_type:
            headers["Content-Type"] = content_type
        req = Request(self.base + path, data=body, method=method, headers=headers)
        with urlopen(req, timeout=120) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None

    def products(self) -> list[dict]:
        items, offset = [], 0
        while True:
            page = self._call("GET", "/products?" + urlencode({"limit": 1000, "offset": offset}))
            items += page["items"]
            offset += len(page["items"])
            if not page["items"] or offset >= page["total"]:
                return items

    def upload(self, product_id: str, filename: str, data: bytes, source_url: str | None, title: str | None):
        boundary = uuid.uuid4().hex
        buf = io.BytesIO()

        def part(name: str, value: str):
            buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n".encode())
            buf.write(value.encode("utf-8") + b"\r\n")

        if source_url:
            part("source_url", source_url)
        if title:
            part("title", title)
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        buf.write(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{quote(filename)}\"; filename*=UTF-8''{quote(filename)}\r\n"
            f"Content-Type: {ctype}\r\n\r\n".encode()
        )
        buf.write(data + b"\r\n")
        buf.write(f"--{boundary}--\r\n".encode())
        return self._call(
            "POST", f"/products/{product_id}/documents", buf.getvalue(), f"multipart/form-data; boundary={boundary}"
        )


def _error_text(e: HTTPError) -> str:
    try:
        body = json.loads(e.read())
        return body.get("detail") or body.get("message") or str(body)
    except Exception:
        return f"HTTP {e.code}"


# ------------------------------------------------------------------ matching


def match(folder: Folder, by_isin: dict[str, dict], by_series: dict[tuple[str, str], dict]) -> dict | None:
    m = ISIN_RE.search(folder.name)
    if m and m.group(0) in by_isin:
        return by_isin[m.group(0)]
    token = re.split(r"\s+—\s+|\s+", folder.name.strip(), maxsplit=1)[0]
    return by_series.get((folder.issuer.casefold(), token.casefold()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="the .zip archive or an unpacked folder")
    ap.add_argument("--url", default=os.environ.get("SPM_URL", "http://localhost:8080"), help="public URL of SPM")
    ap.add_argument("--token", default=os.environ.get("SPM_TOKEN"), help="personal access token (or SPM_TOKEN)")
    ap.add_argument("--dry-run", action="store_true", help="only show what would be attached")
    ap.add_argument("--skip-sources-note", action="store_true", help=f"do not attach {SOURCES_FILE} itself")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not args.token:
        print("Нужен токен доступа: --token или переменная SPM_TOKEN", file=sys.stderr)
        return 2

    api = Api(args.url, args.token)
    try:
        products = api.products()
    except HTTPError as e:
        print(f"API: {_error_text(e)}", file=sys.stderr)
        return 1
    except URLError as e:
        print(f"API недоступен ({args.url}): {e.reason}", file=sys.stderr)
        return 1
    by_isin = {p["isin"]: p for p in products if p.get("isin")}
    by_series = {(p["issuer_group"].casefold(), p["series"].casefold()): p for p in products if p.get("series")}

    folders = read_source(args.source)
    stats = {"attached": 0, "already": 0, "failed": 0, "skipped_files": 0}
    unmatched: list[str] = []
    for folder in folders:
        if folder.issuer in SKIP_FOLDERS:
            unmatched.append(f"{folder.issuer}/{folder.name} (общий документ эмитента)")
            continue
        product = match(folder, by_isin, by_series)
        if product is None:
            unmatched.append(f"{folder.issuer}/{folder.name}")
            continue
        sources = parse_sources(folder.files.get(SOURCES_FILE, b"").decode("utf-8", "replace"))
        label = f"{product['issuer_group']} {product['series']}"
        for fname, data in sorted(folder.files.items()):
            ext = os.path.splitext(fname)[1].lower()
            if ext not in ALLOWED:
                stats["skipped_files"] += 1
                print(f"  ~ {label}: {fname} — тип файла не поддерживается")
                continue
            is_note = fname == SOURCES_FILE
            if is_note and args.skip_sources_note:
                continue
            title = "Источники (сводка по выпуску)" if is_note else None
            if args.dry_run:
                print(f"  · {label}: {fname}" + (f"  ← {sources[fname]}" if fname in sources else ""))
                continue
            try:
                api.upload(product["id"], os.path.basename(fname), data, sources.get(fname), title)
                stats["attached"] += 1
                print(f"  + {label}: {fname}")
            except HTTPError as e:
                if e.code == 409:
                    stats["already"] += 1
                else:
                    stats["failed"] += 1
                    print(f"  ! {label}: {fname} — {_error_text(e)}")

    print()
    print(
        f"Папок: {len(folders)}; прикреплено файлов: {stats['attached']}, уже были: {stats['already']}, "
        f"ошибок: {stats['failed']}, пропущено по типу: {stats['skipped_files']}"
    )
    if unmatched:
        print(f"Без карточки в каталоге ({len(unmatched)}):")
        for u in unmatched:
            print(f"  - {u}")
    return 1 if stats["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
