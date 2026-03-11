import mimetypes

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models import Document
from app.db.session import get_db

router = APIRouter()


@router.get("/documents/{doc_id}")
def get_document(doc_id: str, db: Session = Depends(get_db)):
    document = db.get(Document, doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    mime = document.mime
    if not mime:
        guessed_mime, _ = mimetypes.guess_type(document.filename or document.path)
        if guessed_mime:
            mime = guessed_mime
            document.mime = guessed_mime
            db.commit()
            db.refresh(document)

    return {
        "doc_id": document.doc_id,
        "filename": document.filename,
        "path": document.path,
        "mime": mime,
        "size_bytes": document.size_bytes,
        "mtime": document.mtime,
        "status": document.status,
    }
