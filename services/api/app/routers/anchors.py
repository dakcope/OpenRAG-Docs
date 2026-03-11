from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from opensearchpy import exceptions as os_exceptions

from app.db.models import Anchor, Document, DocumentAnchor
from app.opensearch_client import get_opensearch_client
from app.db.session import get_db

router = APIRouter()


@router.get("/documents/{doc_id}/anchors")
def get_document_anchors(doc_id: str, db: Session = Depends(get_db)):
    document = db.get(Document, doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    anchors = db.execute(
        select(Anchor.anchor_id, Anchor.name)
        .join(DocumentAnchor, DocumentAnchor.anchor_id == Anchor.anchor_id)
        .where(DocumentAnchor.doc_id == doc_id)
        .order_by(Anchor.name.asc())
    ).all()

    return [{"anchor_id": anchor_id, "name": name} for anchor_id, name in anchors]


@router.post("/documents/{doc_id}/anchors")
def add_document_anchors(doc_id: str, payload: dict, db: Session = Depends(get_db)):
    document = db.get(Document, doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    raw_anchors = payload.get("anchors", [])
    if not isinstance(raw_anchors, list):
        raise HTTPException(status_code=400, detail="anchors must be a list")

    names = [str(name).strip() for name in raw_anchors if str(name).strip()]
    if not names:
        return {"added": 0}

    added = 0
    for name in names:
        anchor = db.execute(select(Anchor).where(Anchor.name == name)).scalar_one_or_none()
        if anchor is None:
            anchor = Anchor(name=name)
            db.add(anchor)
            db.flush()

        exists = db.execute(
            select(DocumentAnchor).where(
                DocumentAnchor.doc_id == doc_id, DocumentAnchor.anchor_id == anchor.anchor_id
            )
        ).scalar_one_or_none()
        if exists is None:
            db.add(DocumentAnchor(doc_id=doc_id, anchor_id=anchor.anchor_id))
            added += 1

    db.commit()

    try:
        client = get_opensearch_client()
        anchors_list = db.execute(
            select(Anchor.name)
            .join(DocumentAnchor, DocumentAnchor.anchor_id == Anchor.anchor_id)
            .where(DocumentAnchor.doc_id == doc_id)
        ).scalars().all()
        client.update(
            index="docs",
            id=doc_id,
            body={"doc": {"anchors": anchors_list}},
            refresh=False,
        )
    except (os_exceptions.ConnectionError, os_exceptions.TransportError, os_exceptions.NotFoundError):
        pass

    return {"added": added}


@router.delete("/documents/{doc_id}/anchors/{anchor_id}")
def delete_document_anchor(doc_id: str, anchor_id: str, db: Session = Depends(get_db)):
    deleted = db.execute(
        select(DocumentAnchor).where(
            DocumentAnchor.doc_id == doc_id, DocumentAnchor.anchor_id == anchor_id
        )
    ).scalar_one_or_none()

    if deleted is None:
        raise HTTPException(status_code=404, detail="Anchor link not found")

    db.delete(deleted)
    db.commit()

    try:
        client = get_opensearch_client()
        anchors_list = db.execute(
            select(Anchor.name)
            .join(DocumentAnchor, DocumentAnchor.anchor_id == Anchor.anchor_id)
            .where(DocumentAnchor.doc_id == doc_id)
        ).scalars().all()
        client.update(
            index="docs",
            id=doc_id,
            body={"doc": {"anchors": anchors_list}},
            refresh=False,
        )
    except (os_exceptions.ConnectionError, os_exceptions.TransportError, os_exceptions.NotFoundError):
        pass

    return {"deleted": True}


@router.get("/anchors/suggest")
def suggest_anchors(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    query = q.strip()
    if not query:
        return []

    anchors = db.execute(
        select(Anchor.anchor_id, Anchor.name)
        .where(
            or_(
                Anchor.name.ilike(f"%{query}%"),
                Anchor.synonyms.any(query),
            )
        )
        .order_by(Anchor.name.asc())
        .limit(10)
    ).all()

    return [{"anchor_id": anchor_id, "name": name} for anchor_id, name in anchors]
