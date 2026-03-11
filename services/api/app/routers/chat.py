from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import os

from app.chat_rag import build_answer, retrieve_sources
from app.db.session import get_db

router = APIRouter()


@router.post("/chat")
def chat(payload: dict, db: Session = Depends(get_db)):
    message = str(payload.get("message", "")).strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    history = payload.get("history", [])
    scope = payload.get("scope", {}) or {}
    doc_id = scope.get("doc_id")

    top_k = int(os.getenv("CHAT_TOP_K", "5"))
    try:
        sources = retrieve_sources(message=message, db=db, scope_doc_id=doc_id, top_k=top_k)
    except RuntimeError:
        raise HTTPException(status_code=503, detail="OpenSearch is unavailable")

    return build_answer(message=message, sources=sources, db=db)
