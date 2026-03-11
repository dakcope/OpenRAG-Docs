import mimetypes
import os
from pathlib import Path
from urllib.parse import quote

import requests
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.models import Document
from app.db.session import get_db
from app.settings import settings

router = APIRouter()


def _build_content_disposition(disposition_type: str, filename: str) -> str:
    ascii_fallback = filename.encode("ascii", "ignore").decode("ascii") or "file"
    encoded_filename = quote(filename)
    return f"{disposition_type}; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded_filename}"


def _resolve_document_file(document: Document) -> Path:
    docs_root = Path(settings.DOCS_ROOT).resolve()
    absolute_path = (docs_root / document.path).resolve()

    if not absolute_path.is_relative_to(docs_root):
        print(
            f"file_debug: DOCS_ROOT={docs_root} doc.path={document.path} "
            f"resolved_full_path={absolute_path} reason=outside_docs_root"
        )
        raise HTTPException(status_code=404, detail="File not found")
    if not absolute_path.exists() or not absolute_path.is_file():
        print(
            f"file_debug: DOCS_ROOT={docs_root} doc.path={document.path} "
            f"resolved_full_path={absolute_path} reason=missing_on_disk"
        )
        raise HTTPException(status_code=404, detail="File not found")

    return absolute_path


def _build_file_response(document: Document, disposition_type: str, db: Session) -> FileResponse:
    file_path = _resolve_document_file(document)
    mime = document.mime

    if not mime:
        guessed_mime, _ = mimetypes.guess_type(document.filename or document.path)
        mime = guessed_mime or "application/octet-stream"
        if guessed_mime:
            document.mime = guessed_mime
            db.commit()
            db.refresh(document)

    headers = {"Content-Disposition": _build_content_disposition(disposition_type, document.filename)}
    return FileResponse(path=file_path, media_type=mime, filename=None, headers=headers)


def _get_document_or_404(doc_id: str, db: Session) -> Document:
    document = db.get(Document, doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.api_route("/files/{doc_id}/raw", methods=["GET", "HEAD"])
def get_raw_file(doc_id: str, db: Session = Depends(get_db)):
    document = _get_document_or_404(doc_id, db)
    return _build_file_response(document, "inline", db)


@router.api_route("/files/{doc_id}/download", methods=["GET", "HEAD"])
def download_file(doc_id: str, db: Session = Depends(get_db)):
    document = _get_document_or_404(doc_id, db)
    return _build_file_response(document, "attachment", db)


@router.api_route("/files/{doc_id}/preview.pdf", methods=["GET", "HEAD"])
def preview_file(doc_id: str, db: Session = Depends(get_db)):
    document = _get_document_or_404(doc_id, db)
    source_path = _resolve_document_file(document)

    mime = document.mime
    if not mime:
        guessed_mime, _ = mimetypes.guess_type(document.filename or document.path)
        if guessed_mime:
            mime = guessed_mime
            document.mime = guessed_mime
            db.commit()
            db.refresh(document)

    extension = Path(document.filename or document.path).suffix.lower()
    if mime == "application/pdf" or extension == ".pdf":
        return _build_file_response(document, "inline", db)

    if extension not in {".docx", ".pptx", ".ppt"}:
        raise HTTPException(status_code=415, detail="Preview not supported for this format")

    cache_dir = Path(settings.PREVIEW_CACHE_DIR).resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = (cache_dir / f"{document.doc_id}.pdf").resolve()

    if cache_path.exists():
        if cache_path.stat().st_mtime >= source_path.stat().st_mtime:
            headers = {"Content-Disposition": _build_content_disposition("inline", f"{document.doc_id}.pdf")}
            return FileResponse(path=cache_path, media_type="application/pdf", filename=None, headers=headers)

    converter_url = settings.CONVERTER_URL.rstrip("/")
    response = requests.post(
        f"{converter_url}/convert",
        json={"input_path": str(source_path), "output_path": str(cache_path)},
        timeout=120,
    )
    if not response.ok:
        raise HTTPException(status_code=502, detail="Converter error")

    if not cache_path.exists():
        raise HTTPException(status_code=500, detail="Preview not created")

    headers = {"Content-Disposition": _build_content_disposition("inline", f"{document.doc_id}.pdf")}
    return FileResponse(path=cache_path, media_type="application/pdf", filename=None, headers=headers)
